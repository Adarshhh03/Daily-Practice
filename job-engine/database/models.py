from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text,
    JSON, ForeignKey, Enum, Index, create_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
import enum

Base = declarative_base()


class ApplicationStatus(str, enum.Enum):
    PENDING = "pending"
    APPLIED = "applied"
    VIEWED = "viewed"
    ASSESSMENT = "assessment"
    INTERVIEW = "interview"
    REJECTED = "rejected"
    OFFER = "offer"
    ACCEPTED = "accepted"
    WITHDRAWN = "withdrawn"


class JobStatus(str, enum.Enum):
    NEW = "new"
    SCORED = "scored"
    APPLIED = "applied"
    SKIPPED = "skipped"
    EXPIRED = "expired"


class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    phone = Column(String(50))
    location = Column(String(255))
    linkedin_url = Column(String(500))
    github_url = Column(String(500))
    portfolio_url = Column(String(500))
    summary = Column(Text)
    salary_min = Column(Integer)
    salary_max = Column(Integer)
    currency = Column(String(10), default="USD")
    notice_period_days = Column(Integer, default=30)
    work_authorization = Column(String(100), default="Authorized")
    remote_preference = Column(String(50), default="hybrid")
    willing_to_relocate = Column(Boolean, default=False)
    preferred_locations = Column(JSON, default=list)
    years_of_experience = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    skills = relationship("CandidateSkill", back_populates="candidate", cascade="all, delete-orphan")
    experiences = relationship("Experience", back_populates="candidate", cascade="all, delete-orphan")
    educations = relationship("Education", back_populates="candidate", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="candidate", cascade="all, delete-orphan")
    certifications = relationship("Certification", back_populates="candidate", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="candidate", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="candidate")


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    skill_name = Column(String(100), nullable=False)
    proficiency = Column(String(50), default="intermediate")
    years = Column(Float, default=0.0)
    category = Column(String(100))

    candidate = relationship("Candidate", back_populates="skills")

    __table_args__ = (Index("idx_candidate_skill", "candidate_id", "skill_name"),)


class Experience(Base):
    __tablename__ = "experiences"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    company = Column(String(255), nullable=False)
    title = Column(String(255), nullable=False)
    location = Column(String(255))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    is_current = Column(Boolean, default=False)
    description = Column(Text)
    technologies = Column(JSON, default=list)
    duration_months = Column(Integer, default=0)

    candidate = relationship("Candidate", back_populates="experiences")


class Education(Base):
    __tablename__ = "educations"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    institution = Column(String(255), nullable=False)
    degree = Column(String(255))
    field_of_study = Column(String(255))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    gpa = Column(Float)
    description = Column(Text)

    candidate = relationship("Candidate", back_populates="educations")


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    technologies = Column(JSON, default=list)
    url = Column(String(500))
    github_url = Column(String(500))
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    highlights = Column(JSON, default=list)

    candidate = relationship("Candidate", back_populates="projects")


class Certification(Base):
    __tablename__ = "certifications"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    name = Column(String(255), nullable=False)
    issuer = Column(String(255))
    issue_date = Column(DateTime)
    expiry_date = Column(DateTime)
    credential_id = Column(String(255))
    url = Column(String(500))

    candidate = relationship("Candidate", back_populates="certifications")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    doc_type = Column(String(50), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    is_base = Column(Boolean, default=False)
    version = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)

    candidate = relationship("Candidate", back_populates="documents")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)
    external_id = Column(String(255))
    source = Column(String(100), nullable=False)
    company = Column(String(255), nullable=False)
    title = Column(String(255), nullable=False)
    location = Column(String(255))
    is_remote = Column(Boolean, default=False)
    job_type = Column(String(50))
    experience_required = Column(String(100))
    experience_years_min = Column(Float, default=0.0)
    experience_years_max = Column(Float, default=99.0)
    salary_min = Column(Integer)
    salary_max = Column(Integer)
    currency = Column(String(10), default="USD")
    description = Column(Text)
    requirements = Column(Text)
    required_skills = Column(JSON, default=list)
    nice_to_have_skills = Column(JSON, default=list)
    apply_url = Column(String(500), nullable=False)
    company_website = Column(String(500))
    posted_date = Column(DateTime)
    deadline = Column(DateTime)
    status = Column(String(50), default=JobStatus.NEW)
    match_score = Column(Float, default=0.0)
    skill_score = Column(Float, default=0.0)
    experience_score = Column(Float, default=0.0)
    project_score = Column(Float, default=0.0)
    location_score = Column(Float, default=0.0)
    top_keywords = Column(JSON, default=list)
    ats_keywords = Column(JSON, default=list)
    collected_at = Column(DateTime, default=datetime.utcnow)
    scored_at = Column(DateTime)

    applications = relationship("Application", back_populates="job")

    __table_args__ = (
        Index("idx_job_source_external", "source", "external_id", unique=True),
        Index("idx_job_score", "match_score"),
        Index("idx_job_status", "status"),
    )


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    status = Column(String(50), default=ApplicationStatus.PENDING)
    match_score = Column(Float, default=0.0)
    resume_version = Column(String(255))
    resume_path = Column(String(500))
    cover_letter_path = Column(String(500))
    applied_at = Column(DateTime)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    notes = Column(Text)
    error_message = Column(Text)
    form_data = Column(JSON, default=dict)
    interview_date = Column(DateTime)
    offer_amount = Column(Integer)
    rejection_reason = Column(Text)

    candidate = relationship("Candidate", back_populates="applications")
    job = relationship("Job", back_populates="applications")
    email_events = relationship("EmailEvent", back_populates="application")


class EmailEvent(Base):
    __tablename__ = "email_events"

    id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("applications.id"))
    email_subject = Column(String(500))
    email_from = Column(String(255))
    email_date = Column(DateTime)
    event_type = Column(String(50))
    raw_snippet = Column(Text)
    processed_at = Column(DateTime, default=datetime.utcnow)

    application = relationship("Application", back_populates="email_events")


class SkillWeight(Base):
    __tablename__ = "skill_weights"

    id = Column(Integer, primary_key=True)
    skill_name = Column(String(100), unique=True, nullable=False)
    base_weight = Column(Float, default=1.0)
    adjusted_weight = Column(Float, default=1.0)
    applications_count = Column(Integer, default=0)
    interviews_count = Column(Integer, default=0)
    offers_count = Column(Integer, default=0)
    success_rate = Column(Float, default=0.0)
    last_updated = Column(DateTime, default=datetime.utcnow)


class SystemLog(Base):
    __tablename__ = "system_logs"

    id = Column(Integer, primary_key=True)
    level = Column(String(20), nullable=False)
    module = Column(String(100))
    message = Column(Text, nullable=False)
    details = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db(database_url: str):
    engine = create_engine(database_url, echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return engine, Session
