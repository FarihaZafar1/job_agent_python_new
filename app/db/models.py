"""
DATABASE MODELS
SQLite database for jobs, applications, CV versions, follow-ups
"""

from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Float, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

os.makedirs("data", exist_ok=True)
DATABASE_URL = "sqlite:///./data/jobs.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    company = Column(String, nullable=False)
    location = Column(String, nullable=False)
    type = Column(String, default="Entry Level")
    salary = Column(String, default="Not specified")
    match_score = Column(Float, default=0.0)
    status = Column(String, default="pending")  # pending, approved, applying, applied, skipped, failed
    notes = Column(Text, nullable=True)
    source = Column(String)
    source_url = Column(String, unique=True)
    apply_via = Column(String, default="portal")  # portal, email
    apply_email = Column(String, nullable=True)
    company_phone = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    extracted_skills = Column(Text, nullable=True)  # JSON string from spaCy
    matched_skills = Column(Text, nullable=True)
    missing_skills = Column(Text, nullable=True)
    posted_at = Column(String, nullable=True)
    found_at = Column(DateTime, default=datetime.utcnow)
    applied_at = Column(DateTime, nullable=True)
    notified = Column(Boolean, default=False)
    followup_count = Column(Integer, default=0)
    last_followup_at = Column(DateTime, nullable=True)

    applications = relationship("Application", back_populates="job")
    cv_versions = relationship("CVVersion", back_populates="job")
    followups = relationship("FollowUp", back_populates="job")


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    method = Column(String)  # email, portal
    email_sent = Column(Text, nullable=True)
    portal_url = Column(String, nullable=True)
    applied_at = Column(DateTime, default=datetime.utcnow)
    notes = Column(Text, nullable=True)

    job = relationship("Job", back_populates="applications")


class CVVersion(Base):
    __tablename__ = "cv_versions"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    version = Column(Text)  # JSON string
    match_score = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("Job", back_populates="cv_versions")


class FollowUp(Base):
    __tablename__ = "followups"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    method = Column(String)  # call, email, whatsapp
    contact = Column(String)  # phone/email used
    message = Column(Text, nullable=True)
    status = Column(String, default="pending")  # pending, completed, no_response
    scheduled_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)

    job = relationship("Job", back_populates="followups")


class Setting(Base):
    __tablename__ = "settings"

    key = Column(String, primary_key=True)
    value = Column(Text)


def init_db():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    defaults = {
        "locations": '["Lahore", "Islamabad", "Remote"]',
        "job_types": '["Internship", "Entry Level", "Trainee"]',
        "keywords": '["web developer", "software developer", "trainee developer", "AI ML intern", "machine learning intern", "frontend developer", "backend developer", "MERN developer", "React developer", "Node.js developer"]',
        "min_salary": "30000",
        "confirm_before_apply": "true",
        "notify_email": "",
        "min_match_score": "35"
    }
    for k, v in defaults.items():
        existing = db.query(Setting).filter(Setting.key == k).first()
        if not existing:
            db.add(Setting(key=k, value=v))
    db.commit()
    db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()