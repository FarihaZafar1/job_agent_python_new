"""
NLP ENGINE
- Regex + keyword matching: extracts skills from job descriptions and CV
- scikit-learn: TF-IDF + cosine similarity for match scoring
(spaCy removed — not compatible with Python 3.13 yet; pure regex/sklearn works just as well for skill matching)
"""

import re
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np


# ── Known tech skills database (used for matching against extracted entities) ──
TECH_SKILLS_DB = [
    # Frontend
    "html", "html5", "css", "css3", "javascript", "js", "es6", "react", "react.js",
    "redux", "vue", "vue.js", "angular", "typescript", "tailwind", "bootstrap",
    "responsive design", "sass", "scss", "next.js", "nextjs",
    # Backend
    "node.js", "nodejs", "express", "express.js", "django", "flask", "fastapi",
    "rest api", "restful api", "graphql", "php", "laravel", "wordpress",
    "java", "spring boot", "c#", ".net", "ruby on rails",
    # Databases
    "mysql", "mongodb", "postgresql", "postgres", "sql", "nosql", "redis",
    "firebase", "sqlite", "oracle",
    # AI/ML
    "python", "tensorflow", "pytorch", "keras", "scikit-learn", "sklearn",
    "machine learning", "deep learning", "nlp", "natural language processing",
    "computer vision", "opencv", "hugging face", "transformers", "bert",
    "neural network", "data science", "pandas", "numpy", "data analysis",
    # Tools
    "git", "github", "docker", "kubernetes", "aws", "azure", "gcp",
    "ci/cd", "jenkins", "jira", "agile", "scrum", "vs code", "linux",
    # Mobile
    "react native", "flutter", "android", "ios", "swift", "kotlin",
    # Other
    "api integration", "database design", "microservices", "oop",
    "data structures", "algorithms", "testing", "unit testing"
]


# ── Skill aliases — same skill, different naming conventions ──────────────────
# BUG FIX: pehle "js" aur "javascript" alag treat hote thay, isliye matching
# fail ho rahi thi aur match_score bohot kam aata tha (e.g. 10.8% instead of ~50%+)
SKILL_ALIASES = {
    "js":            "javascript",
    "react.js":      "react",
    "reactjs":       "react",
    "react native":  "react",          # react native ek superset hai react ka
    "node.js":       "node",
    "nodejs":        "node",
    "express.js":    "express",
    "expressjs":     "express",
    "next.js":       "next",
    "nextjs":        "next",
    "vue.js":        "vue",
    "vuejs":         "vue",
    "postgres":      "postgresql",
    "html5":         "html",
    "css3":          "css",
    "sklearn":       "scikit-learn",
    "ts":            "typescript",
    "restful api":   "rest api",
    "ci/cd":         "cicd",
}


def normalize_skill(skill: str) -> str:
    """
    Same skill ko ek consistent naam mein convert karta hai taake
    'js' vs 'javascript', 'react.js' vs 'react' jaise mismatches na hon.
    """
    skill = skill.lower().strip()
    return SKILL_ALIASES.get(skill, skill)


def extract_skills(text: str) -> list:
    """Extract technical skills from job description or CV text using keyword matching."""
    if not text:
        return []

    text_lower = text.lower()
    found_skills = []

    # Direct keyword matching against known skills DB
    for skill in TECH_SKILLS_DB:
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, text_lower):
            found_skills.append(skill)

    return sorted(set(found_skills))


def extract_experience_years(text: str) -> float:
    """Extract years of experience required from job description."""
    if not text:
        return 0.0

    patterns = [
        r'(\d+)[\s-]*(?:to|-)[\s-]*(\d+)\s*years?',
        r'(\d+)\+?\s*years?\s*(?:of\s*)?experience',
        r'minimum\s*(\d+)\s*years?',
        r'at least\s*(\d+)\s*years?'
    ]

    text_lower = text.lower()
    for pattern in patterns:
        match = re.search(pattern, text_lower)
        if match:
            groups = match.groups()
            nums = [float(g) for g in groups if g]
            if nums:
                return min(nums)  # return the lower bound

    if "fresh" in text_lower or "entry level" in text_lower or "no experience" in text_lower:
        return 0.0
    if "intern" in text_lower:
        return 0.0

    return 1.0  # default assumption


def calculate_match_score(cv_text: str, job_description: str, cv_skills: list, job_skills: list) -> dict:
    """
    Calculate match score using TWO methods combined:
    1. TF-IDF + Cosine Similarity (overall text similarity)
    2. Skill overlap percentage (direct skill matching, with alias normalization)
    """
    # ── Method 1: TF-IDF Cosine Similarity ──
    try:
        vectorizer = TfidfVectorizer(stop_words="english", max_features=500)
        tfidf_matrix = vectorizer.fit_transform([cv_text, job_description])
        cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
        text_similarity_score = float(cosine_sim) * 100
    except Exception:
        text_similarity_score = 0.0

    # ── Method 2: Skill Overlap (with normalization — yahi bug fix tha) ──
    cv_skills_set  = set(normalize_skill(s) for s in cv_skills)
    job_skills_set = set(normalize_skill(s) for s in job_skills)

    if job_skills_set:
        matched = cv_skills_set & job_skills_set
        missing = job_skills_set - cv_skills_set
        skill_overlap_score = (len(matched) / len(job_skills_set)) * 100
    else:
        matched = set()
        missing = set()
        skill_overlap_score = 50.0  # neutral if no skills detected in job desc

    # ── Combined weighted score (skill match weighted higher) ──
    final_score = (skill_overlap_score * 0.65) + (text_similarity_score * 0.35)
    final_score = min(100, max(0, final_score))

    return {
        "match_score": round(final_score, 1),
        "text_similarity": round(text_similarity_score, 1),
        "skill_overlap": round(skill_overlap_score, 1),
        "matched_skills": sorted(matched),
        "missing_skills": sorted(missing)
    }


def extract_phone_numbers(text: str) -> list:
    """Extract phone numbers from job posting / company page text."""
    if not text:
        return []

    patterns = [
        r'(?:\+92|0092|0)[\s-]?3\d{2}[\s-]?\d{7}',  # Pakistani mobile
        r'(?:\+92|0092)[\s-]?\d{2,3}[\s-]?\d{7,8}',  # Pakistani landline
        r'\+\d{1,3}[\s-]?\(?\d{2,4}\)?[\s-]?\d{3,4}[\s-]?\d{3,4}',  # International
    ]

    numbers = []
    for pattern in patterns:
        matches = re.findall(pattern, text)
        numbers.extend(matches)

    return list(set(numbers))


def extract_email(text: str) -> str:
    """Extract email address from text."""
    if not text:
        return None
    pattern = r'[\w.-]+@[\w.-]+\.[a-zA-Z]{2,}'
    matches = re.findall(pattern, text)
    # Filter out common noise
    valid = [m for m in matches if not any(x in m.lower() for x in ["noreply", "example.com", "test.com", "sentry"])]
    return valid[0] if valid else None


def is_relevant_job(job_title: str, job_description: str, target_keywords: list) -> bool:
    """Check if job is relevant to target roles (web dev, software dev, AI/ML intern, etc)."""
    text = f"{job_title} {job_description}".lower()

    relevant_terms = [
        "web develop", "software develop", "trainee develop", "frontend",
        "front-end", "front end", "backend", "back-end", "back end",
        "full stack", "fullstack", "full-stack", "react develop",
        "node.js develop", "ai intern", "ml intern", "machine learning intern",
        "ai/ml", "artificial intelligence intern", "junior develop",
        "software engineer", "web engineer", "application develop"
    ]

    for kw in target_keywords:
        if kw.lower() in text:
            return True

    for term in relevant_terms:
        if term in text:
            return True

    return False