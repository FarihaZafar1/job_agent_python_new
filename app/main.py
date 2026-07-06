"""
MAIN FASTAPI APP
Job search agent orchestrator — Python backend
"""

import os
import json
import asyncio
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
load_dotenv()

from app.db.models import init_db, get_db, Job, Application, CVVersion, Setting, FollowUp
from app.agents.scraper import search_all_jobs, get_job_detail
from app.agents.cv_agent import evaluate_job, customize_cv, generate_application_email
from app.agents.apply_agent import apply_via_portal, generate_email_and_send
from app.agents.followup_agent import generate_followup_script, schedule_followup, get_due_followups, extract_company_contact
from app.agents.notify_agent import send_approval_email
from app.agents import discord_bot

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print("✅ Database initialized")

    # Start Discord bot in background
    discord_bot.setup_discord(apply_callback=apply_to_job_async, skip_callback=skip_job_async)
    if os.getenv("DISCORD_TOKEN"):
        asyncio.create_task(discord_bot.start_bot())

    # Schedule periodic agent runs
    scheduler.add_job(run_agent_cycle, "interval", hours=2, args=["scheduled"])
    scheduler.add_job(process_due_followups, "interval", hours=6)
    scheduler.start()

    print("🤖 Job Agent (Python/FastAPI) ready!")
    yield
    scheduler.shutdown()


app = FastAPI(title="Fariha Job Agent", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/dashboard")
def dashboard():
    return FileResponse("static/dashboard.html")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/")
def health():
    return {"status": "Job Agent (Python) running 🤖", "version": "1.0.0"}


# ── Core agent cycle ──────────────────────────────────────────────────────────
async def run_agent_cycle(trigger: str = "manual"):
    """
    Full pipeline:
    1. Scrape jobs (Playwright)
    2. NLP evaluate + score (spaCy + sklearn)
    3. Save relevant jobs to DB
    4. Notify (Discord + Email) for approval
    """
    print(f"\n🤖 Agent cycle starting — trigger: {trigger}")

    from app.db.models import SessionLocal
    db = SessionLocal()

    try:
        settings = {s.key: s.value for s in db.query(Setting).all()}
        keywords = json.loads(settings.get("keywords", "[]"))
        locations = json.loads(settings.get("locations", '["Lahore","Islamabad","Remote"]'))
        min_score = float(settings.get("min_match_score", "65"))

        # 1. Scrape
        raw_jobs = await search_all_jobs(keywords, locations)
        print(f"📥 Scraped {len(raw_jobs)} raw jobs")

        new_count = 0
        for raw_job in raw_jobs:
            existing = db.query(Job).filter(Job.source_url == raw_job["source_url"]).first()
            if not existing:
                existing = db.query(Job).filter(
                    Job.company == raw_job["company"],
                    Job.title == raw_job["title"],
                    Job.status.in_(["applied", "failed", "skipped"])
                ).first()
            if existing:
                continue

            # Fetch full description if missing/short (needed for accurate NLP scoring)
            description = raw_job.get("description", "")
            if len(description) < 100 and raw_job.get("source_url"):
                try:
                    detail = await get_job_detail(raw_job["source_url"])
                    if detail.get("description"):
                        description = detail["description"]
                except Exception as e:
                    print(f"Detail fetch failed for {raw_job['title']}: {e}")

            # 2. NLP Evaluate
            evaluation = evaluate_job(raw_job["title"], description, raw_job["location"])

            if not evaluation["relevant"] or evaluation["match_score"] < min_score:
                print(f"⏭️  Skipped: {raw_job['title']} — score: {evaluation['match_score']}, relevant: {evaluation['relevant']}")
                continue

            job_type = "Internship" if "intern" in raw_job["title"].lower() else "Entry Level"

            job = Job(
                title=raw_job["title"],
                company=raw_job["company"],
                location=raw_job["location"],
                type=job_type,
                salary=raw_job.get("salary", "Not specified"),
                match_score=evaluation["match_score"],
                status="pending",
                source=raw_job["source"],
                source_url=raw_job["source_url"],
                description=description,
                extracted_skills=json.dumps(evaluation.get("job_skills_detected", [])),
                matched_skills=json.dumps(evaluation.get("matched_skills", [])),
                missing_skills=json.dumps(evaluation.get("missing_skills", [])),
                apply_via="portal"
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            new_count += 1

            # 3. Notify
            job_dict = {
                "id": job.id, "title": job.title, "company": job.company,
                "location": job.location, "salary": job.salary,
                "match_score": job.match_score, "source": job.source,
                "source_url": job.source_url, "apply_via": job.apply_via
            }
            await discord_bot.send_job_alert(job_dict)
            send_approval_email(job_dict)
            job.notified = True
            db.commit()

        print(f"✅ Agent cycle complete — {new_count} new relevant jobs found")

    except Exception as e:
        print(f"❌ Agent cycle error: {e}")
    finally:
        db.close()


# ── Apply to a specific job (called from Discord, dashboard, or email link) ───
async def apply_to_job_async(job_id: int) -> dict:
    from app.db.models import SessionLocal
    db = SessionLocal()

    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return {"success": False, "error": "Job not found"}

        job.status = "applying"
        db.commit()

        # Get job detail (email, phone) if not already fetched
        if job.source_url and not job.apply_email:
            detail = await get_job_detail(job.source_url)
            if detail.get("apply_email"):
                job.apply_email = detail["apply_email"]
                job.apply_via = "email"
            if detail.get("company_phone"):
                job.company_phone = detail["company_phone"]
            if detail.get("description") and not job.description:
                job.description = detail["description"]
            db.commit()

        # Customize CV using NLP-driven matched/missing skills
        matched = json.loads(job.matched_skills or "[]")
        missing = json.loads(job.missing_skills or "[]")

        cv_result = customize_cv(job.title, job.description or "", job.company, matched, missing)
        custom_cv = cv_result["cv"]

        cv_version = CVVersion(
            job_id=job.id,
            version=json.dumps(custom_cv),
            match_score=job.match_score
        )
        db.add(cv_version)
        db.commit()

        # Apply
        if job.apply_via == "email" and job.apply_email:
            result = generate_email_and_send(job.title, job.company, job.apply_email, custom_cv)
        else:
            result = await apply_via_portal(job.source_url, job.title, job.company, job.apply_email, custom_cv)

        if result.get("success"):
            job.status = "applied"
            job.applied_at = datetime.utcnow()

            application = Application(
                job_id=job.id,
                method=result.get("method", job.apply_via),
                email_sent=result.get("body"),
                portal_url=job.source_url if result.get("method") == "portal" else None,
                notes=" | ".join(result.get("steps", [])) if "steps" in result else None
            )
            db.add(application)
            db.commit()

            # Schedule follow-up
            schedule_followup(job.id, db, job.company_phone, job.apply_email)
        else:
            job.status = "failed"
            job.notes = result.get("error", "Unknown error")
            db.commit()

        return result

    finally:
        db.close()


async def skip_job_async(job_id: int):
    from app.db.models import SessionLocal
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = "skipped"
            db.commit()
    finally:
        db.close()


async def process_due_followups():
    """Generate and notify about due follow-ups."""
    from app.db.models import SessionLocal
    db = SessionLocal()
    try:
        due = get_due_followups(db)
        for followup in due:
            job = db.query(Job).filter(Job.id == followup.job_id).first()
            if not job:
                continue

            days_since = (datetime.utcnow() - job.applied_at).days if job.applied_at else 5
            script = generate_followup_script(job.title, job.company, days_since, followup.method)

            followup.message = script
            followup.notes = "Script generated — manual action needed"
            db.commit()

            print(f"📞 Follow-up ready for {job.title} @ {job.company}: {script[:100]}...")
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════════════
# API ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/jobs")
def get_jobs(status: str = None, location: str = None, type: str = None, db: Session = Depends(get_db)):
    query = db.query(Job)
    if status == "all":
        pass  # no status filter — every job regardless of status
    elif status:
        query = query.filter(Job.status == status)
    else:
        # Default: hide failed/applied/skipped jobs unless explicitly requested
        query = query.filter(Job.status == "pending")
    if location and location != "all":
        query = query.filter(Job.location.contains(location))
    if type and type != "all":
        query = query.filter(Job.type == type)

    jobs = query.order_by(Job.found_at.desc()).limit(200).all()
    return {"jobs": [job_to_dict(j) for j in jobs]}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        return {"error": "Job not found"}

    cv_version = db.query(CVVersion).filter(CVVersion.job_id == job_id).order_by(CVVersion.created_at.desc()).first()
    return {
        "job": job_to_dict(job),
        "customCV": json.loads(cv_version.version) if cv_version else None
    }


@app.post("/api/agent/run")
async def trigger_agent(background_tasks: BackgroundTasks):
    background_tasks.add_task(run_agent_cycle, "manual_trigger")
    return {"message": "Agent cycle started"}


@app.post("/api/jobs/{job_id}/approve")
async def approve_job(job_id: int, background_tasks: BackgroundTasks):
    background_tasks.add_task(apply_to_job_async, job_id)
    return {"success": True, "message": f"Applying to job {job_id}..."}


@app.post("/api/jobs/{job_id}/skip")
async def skip_job(job_id: int):
    await skip_job_async(job_id)
    return {"success": True}


@app.get("/approve/{job_id}")
async def approve_job_link(job_id: int, background_tasks: BackgroundTasks):
    background_tasks.add_task(apply_to_job_async, job_id)
    return {"message": f"✅ Applying to job {job_id}... check dashboard for status"}


@app.get("/skip/{job_id}")
async def skip_job_link(job_id: int):
    await skip_job_async(job_id)
    return {"message": f"❌ Job {job_id} skipped"}


@app.get("/api/stats")
def get_stats(db: Session = Depends(get_db)):
    total = db.query(Job).count()
    applied = db.query(Job).filter(Job.status == "applied").count()
    pending = db.query(Job).filter(Job.status == "pending").count()
    skipped = db.query(Job).filter(Job.status == "skipped").count()
    avg_match = db.query(func.avg(Job.match_score)).filter(Job.match_score > 0).scalar() or 0

    return {
        "total": total, "applied": applied, "pending": pending,
        "skipped": skipped, "avg_match": round(avg_match, 1)
    }


@app.get("/api/applications")
def get_applications(db: Session = Depends(get_db)):
    apps = db.query(Application).order_by(Application.applied_at.desc()).all()
    result = []
    for a in apps:
        job = db.query(Job).filter(Job.id == a.job_id).first()
        result.append({
            "id": a.id, "title": job.title if job else "—", "company": job.company if job else "—",
            "method": a.method, "match_score": job.match_score if job else 0,
            "applied_at": a.applied_at.isoformat()
        })
    return {"applications": result}


@app.get("/api/followups")
def get_followups(db: Session = Depends(get_db)):
    followups = db.query(FollowUp).order_by(FollowUp.scheduled_at.desc()).all()
    result = []
    for f in followups:
        job = db.query(Job).filter(Job.id == f.job_id).first()
        result.append({
            "id": f.id, "job_title": job.title if job else "—", "company": job.company if job else "—",
            "method": f.method, "contact": f.contact, "message": f.message,
            "status": f.status, "scheduled_at": f.scheduled_at.isoformat()
        })
    return {"followups": result}


@app.post("/api/followups/{followup_id}/complete")
def complete_followup(followup_id: int, db: Session = Depends(get_db)):
    f = db.query(FollowUp).filter(FollowUp.id == followup_id).first()
    if f:
        f.status = "completed"
        f.completed_at = datetime.utcnow()
        db.commit()
    return {"success": True}


@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    settings = db.query(Setting).all()
    return {s.key: s.value for s in settings}


@app.put("/api/settings")
def update_settings(data: dict, db: Session = Depends(get_db)):
    for key, value in data.items():
        setting = db.query(Setting).filter(Setting.key == key).first()
        val_str = json.dumps(value) if isinstance(value, (list, dict)) else str(value)
        if setting:
            setting.value = val_str
        else:
            db.add(Setting(key=key, value=val_str))
    db.commit()
    return {"success": True}


def job_to_dict(job: Job) -> dict:
    return {
        "id": job.id, "title": job.title, "company": job.company,
        "location": job.location, "type": job.type, "salary": job.salary,
        "match_score": job.match_score, "status": job.status,
        "source": job.source, "source_url": job.source_url,
        "apply_via": job.apply_via, "apply_email": job.apply_email,
        "description": job.description,
        "matched_skills": json.loads(job.matched_skills or "[]"),
        "missing_skills": json.loads(job.missing_skills or "[]"),
        "found_at": job.found_at.isoformat() if job.found_at else None,
        "applied_at": job.applied_at.isoformat() if job.applied_at else None
    }


if __name__ == "__main__":
    import uvicorn
    is_dev = os.getenv("ENV", "production") == "development"
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=is_dev)