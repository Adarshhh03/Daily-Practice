import logging
from datetime import datetime
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from database.models import Job, Application, ApplicationStatus, JobStatus

logger = logging.getLogger(__name__)


def upsert_job(db: Session, job_data: Dict) -> Job:
    existing = db.query(Job).filter(
        and_(
            Job.source == job_data["source"],
            Job.external_id == job_data.get("external_id", ""),
        )
    ).first()

    if existing:
        for field in ["title", "company", "description", "requirements", "location"]:
            if job_data.get(field):
                setattr(existing, field, job_data[field])
        return existing

    job = Job(
        source=job_data.get("source", ""),
        external_id=job_data.get("external_id", ""),
        company=job_data.get("company", ""),
        title=job_data.get("title", ""),
        location=job_data.get("location", ""),
        is_remote=job_data.get("is_remote", False),
        job_type=job_data.get("job_type", "full-time"),
        description=job_data.get("description", ""),
        requirements=job_data.get("requirements", ""),
        required_skills=job_data.get("required_skills", []),
        apply_url=job_data.get("apply_url", ""),
        company_website=job_data.get("company_website", ""),
        salary_min=job_data.get("salary_min"),
        salary_max=job_data.get("salary_max"),
        posted_date=job_data.get("posted_date"),
        status=JobStatus.NEW,
    )
    db.add(job)
    db.flush()
    return job


def update_job_scores(db: Session, job_id: int, score_result: Dict) -> None:
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        return
    job.match_score = score_result.get("overall_score", 0.0)
    job.skill_score = score_result.get("skill_score", 0.0)
    job.experience_score = score_result.get("experience_score", 0.0)
    job.project_score = score_result.get("project_score", 0.0)
    job.location_score = score_result.get("location_score", 0.0)
    job.required_skills = score_result.get("required_skills", [])
    job.top_keywords = score_result.get("top_keywords", [])
    job.ats_keywords = score_result.get("ats_keywords", [])
    job.status = JobStatus.SCORED
    job.scored_at = datetime.utcnow()


def get_top_jobs(
    db: Session,
    min_score: float = 0.0,
    limit: int = 50,
    status: Optional[str] = None,
) -> List[Job]:
    query = db.query(Job).filter(Job.match_score >= min_score)
    if status:
        query = query.filter(Job.status == status)
    return query.order_by(desc(Job.match_score)).limit(limit).all()


def get_jobs_for_application(db: Session, min_score: float = 0.80, limit: int = 10) -> List[Job]:
    return (
        db.query(Job)
        .filter(
            and_(
                Job.match_score >= min_score,
                Job.status == JobStatus.SCORED,
                ~Job.applications.any(),
            )
        )
        .order_by(desc(Job.match_score))
        .limit(limit)
        .all()
    )


def create_application(db: Session, candidate_id: int, job_id: int, score: float) -> Application:
    existing = db.query(Application).filter(
        and_(Application.candidate_id == candidate_id, Application.job_id == job_id)
    ).first()
    if existing:
        return existing

    app = Application(
        candidate_id=candidate_id,
        job_id=job_id,
        match_score=score,
        status=ApplicationStatus.PENDING,
    )
    db.add(app)
    db.flush()
    return app


def update_application_status(db: Session, application_id: int, status: str, **kwargs) -> bool:
    app = db.query(Application).filter(Application.id == application_id).first()
    if not app:
        return False
    app.status = status
    app.last_updated = datetime.utcnow()
    for k, v in kwargs.items():
        if hasattr(app, k):
            setattr(app, k, v)
    return True


def get_applications_with_details(db: Session, candidate_id: int) -> List[Dict]:
    apps = (
        db.query(Application)
        .filter(Application.candidate_id == candidate_id)
        .order_by(desc(Application.last_updated))
        .all()
    )
    result = []
    for app in apps:
        result.append({
            "id": app.id,
            "status": app.status,
            "match_score": app.match_score,
            "applied_at": str(app.applied_at) if app.applied_at else None,
            "last_updated": str(app.last_updated),
            "resume_version": app.resume_version,
            "notes": app.notes,
            "company": app.job.company if app.job else "",
            "title": app.job.title if app.job else "",
            "source": app.job.source if app.job else "",
            "apply_url": app.job.apply_url if app.job else "",
            "location": app.job.location if app.job else "",
            "is_remote": app.job.is_remote if app.job else False,
        })
    return result
