"""
CV CUSTOMIZER AGENT
Uses spaCy/sklearn (NLP engine) for skill extraction + match scoring
Uses Groq (LLM) only for generating natural-language CV summary text
"""

import os
import json
from groq import Groq
from app.nlp.engine import extract_skills, calculate_match_score, extract_experience_years, is_relevant_job
from app.nlp.cv_profile import FARIHA_PROFILE, get_full_cv_text

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def evaluate_job(job_title: str, job_description: str, location: str = "") -> dict:
    """
    Full NLP evaluation pipeline:
    1. Check relevance (web dev / software dev / AI-ML intern / trainee)
    2. Extract skills from job description (regex/keyword matching)
    3. Calculate match score (sklearn TF-IDF + cosine similarity + skill overlap)
    """
    if not is_relevant_job(job_title, job_description, []):
        return {
            "relevant": False,
            "match_score": 0,
            "recommendation": "skip",
            "reason": "Senior/management role — not suitable for entry-level candidate"
        }

    target_keywords = [
        "web developer", "software developer", "trainee developer",
        "ai/ml intern", "machine learning intern", "frontend developer", "backend developer"
    ]

    relevant = is_relevant_job(job_title, job_description, target_keywords)
    if not relevant:
        return {
            "relevant": False,
            "match_score": 0,
            "recommendation": "skip",
            "reason": "Job title/description doesn't match target roles (web dev, software dev, AI/ML intern)"
        }

    job_skills = extract_skills(f"{job_title} {job_description}")
    cv_text = get_full_cv_text()
    cv_skills = FARIHA_PROFILE["skills_flat"]

    match_result = calculate_match_score(cv_text, job_description, cv_skills, job_skills)
    required_years = extract_experience_years(job_description)

    experience_ok = required_years <= 2.0  # Fariha has ~1 year combined experience

    recommendation = "apply" if (match_result["match_score"] >= 35 and experience_ok) else "skip"

    return {
        "relevant": True,
        "match_score": match_result["match_score"],
        "text_similarity": match_result["text_similarity"],
        "skill_overlap": match_result["skill_overlap"],
        "job_skills_detected": job_skills,
        "matched_skills": match_result["matched_skills"],
        "missing_skills": match_result["missing_skills"],
        "required_experience_years": required_years,
        "experience_ok": experience_ok,
        "recommendation": recommendation,
        "reason": f"{match_result['match_score']}% match — {len(match_result['matched_skills'])} matching skills"
    }


def customize_cv(job_title: str, job_description: str, company: str, matched_skills: list, missing_skills: list) -> dict:
    """
    Generate tailored CV content using Groq LLM.
    NLP already determined which skills matter (matched_skills) — Groq just writes
    natural language around them.
    """
    prompt = f"""You are a professional CV writer. Create a tailored CV summary for Fariha Zafar applying to this job.

CANDIDATE BASE DATA:
{json.dumps(FARIHA_PROFILE, indent=2)}

TARGET JOB:
Title: {job_title}
Company: {company}
Description: {job_description[:1200]}

NLP ANALYSIS RESULTS (use this to guide what to emphasize):
Matched skills (candidate HAS these, job wants these): {', '.join(matched_skills)}
Missing skills (job wants, candidate doesn't have — downplay or omit): {', '.join(missing_skills)}

Generate a JSON response with EXACTLY this structure, no other text:
{{
  "professional_summary": "2-3 sentences tailored to this exact role, emphasizing matched skills",
  "top_skills": ["8-10 most relevant skills prioritizing matched_skills"],
  "highlighted_experience": [
    {{"role": "...", "company": "...", "period": "...", "bullets": ["reworded bullets using job description keywords"]}}
  ],
  "highlighted_projects": [
    {{"name": "...", "tech": "...", "bullets": ["most relevant bullets"]}}
  ],
  "cover_note": "one paragraph specific to this company and role"
}}"""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=2000
        )
        text = response.choices[0].message.content.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        custom_cv = json.loads(text)
        return {"success": True, "cv": custom_cv}
    except Exception as e:
        print(f"CV customization error: {e}")
        # Fallback: basic template without LLM
        return {
            "success": False,
            "error": str(e),
            "cv": {
                "professional_summary": f"Final-year BSCS student with hands-on experience in {', '.join(matched_skills[:4])}, applying for {job_title} at {company}.",
                "top_skills": matched_skills + FARIHA_PROFILE["skills_flat"][:max(0, 8 - len(matched_skills))],
                "highlighted_experience": FARIHA_PROFILE["experience"],
                "highlighted_projects": FARIHA_PROFILE["projects"][:2],
                "cover_note": f"I am excited to apply for the {job_title} position at {company}."
            }
        }


def generate_application_email(job_title: str, company: str, apply_email: str, custom_cv: dict) -> dict:
    """Generate professional application email using Groq."""
    prompt = f"""Write a professional job application email for Fariha Zafar.

TO: {apply_email}
ROLE: {job_title} at {company}
PROFILE SUMMARY: {custom_cv.get('professional_summary', '')}
TOP SKILLS: {', '.join(custom_cv.get('top_skills', [])[:6])}

Write a concise professional email (max 200 words).

Format EXACTLY as:
Subject: [subject line here]
---
[email body here]"""

    try:
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=500
        )
        text = response.choices[0].message.content.strip()
        parts = text.split("---")
        subject = parts[0].replace("Subject:", "").strip()
        body = parts[1].strip() if len(parts) > 1 else text

        return {"subject": subject, "body": body}
    except Exception as e:
        print(f"Email generation error: {e}")
        return {
            "subject": f"Application for {job_title} — Fariha Zafar",
            "body": f"""Dear Hiring Team at {company},

I am writing to express my interest in the {job_title} position. As a final-year BSCS student at UMT Lahore (GPA 3.58/4.0), I bring hands-on experience in {', '.join(custom_cv.get('top_skills', [])[:5])}.

{custom_cv.get('professional_summary', '')}

I would welcome the opportunity to discuss how I can contribute to {company}.

Best regards,
Fariha Zafar
+92-318-676-4011
zafarfariha66@gmail.com"""
        }