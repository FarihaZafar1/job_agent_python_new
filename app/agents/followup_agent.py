"""
FOLLOW-UP AGENT
Extracts company phone numbers and generates follow-up messages/call scripts
Note: Actual phone calls require Twilio (paid) — this generates WhatsApp/SMS scripts
and tracks follow-up schedule. Manual calling supported via generated scripts.
"""

import os
from datetime import datetime, timedelta
from groq import Groq
from app.nlp.engine import extract_phone_numbers

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def generate_followup_script(job_title: str, company: str, days_since_applied: int, method: str = "call") -> str:
    """Generate a follow-up call script or WhatsApp message."""
    prompt = f"""Generate a brief, professional follow-up {method} script for a job application.

CANDIDATE: Fariha Zafar (final-year BSCS student, UMT Lahore)
JOB: {job_title} at {company}
APPLIED: {days_since_applied} days ago

{"Write a 30-second phone call script (what to say when they answer)." if method == "call" else "Write a short WhatsApp/SMS message (max 50 words)."}
Be polite, professional, and brief. Don't be pushy."""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=300
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        if method == "call":
            return f"""Assalam-o-Alaikum, my name is Fariha Zafar. I applied for the {job_title} position at {company} about {days_since_applied} days ago. I wanted to follow up and check on the status of my application. I remain very interested in this opportunity. Thank you for your time."""
        else:
            return f"Hi! This is Fariha Zafar, I applied for {job_title} at {company} {days_since_applied} days ago. Just following up on my application status. Thank you!"


def schedule_followup(job_id: int, db_session, company_phone: str = None, apply_email: str = None):
    """Schedule a follow-up 5 business days after application."""
    from app.db.models import FollowUp

    followup = FollowUp(
        job_id=job_id,
        method="call" if company_phone else "email",
        contact=company_phone or apply_email or "unknown",
        status="pending",
        scheduled_at=datetime.utcnow() + timedelta(days=5)
    )
    db_session.add(followup)
    db_session.commit()
    return followup


def get_due_followups(db_session):
    """Get all follow-ups that are due (scheduled_at <= now, status=pending)."""
    from app.db.models import FollowUp

    return db_session.query(FollowUp).filter(
        FollowUp.status == "pending",
        FollowUp.scheduled_at <= datetime.utcnow()
    ).all()


def extract_company_contact(job_description: str, company_name: str) -> dict:
    """Extract phone number from job posting for follow-up purposes."""
    phones = extract_phone_numbers(job_description)
    return {
        "phones_found": phones,
        "primary_phone": phones[0] if phones else None
    }
