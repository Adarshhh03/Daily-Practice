import os
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from backend.core.database import get_db
from database.models import Job, Application, Candidate, ApplicationStatus

logger = logging.getLogger(__name__)

router = APIRouter()


# ─── Pydantic Schemas ─────────────────────────────────────────────────────────

class CandidatePreferences(BaseModel):
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    currency: Optional[str] = "USD"
    notice_period_days: Optional[int] = 30
    work_authorization: Optional[str] = "Authorized"
    remote_preference: Optional[str] = "hybrid"
    willing_to_relocate: Optional[bool] = False
    preferred_locations: Optional[List[str]] = []
    location: Optional[str] = None
    summary: Optional[str] = None


class JobSearchRequest(BaseModel):
    query: str
    location: str = ""
    sources: Optional[List[str]] = None
    max_jobs: int = 50


class ApplicationStatusUpdate(BaseModel):
    status: str
    notes: Optional[str] = None


class ScoreRequest(BaseModel):
    candidate_id: int
    min_score: float = 0.0


# ─── Candidate ────────────────────────────────────────────────────────────────

@router.post("/candidates/parse-resume")
async def parse_resume(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
):
    try:
        from config.settings import RESUME_DIR
        from resume_parser.parser import ResumeParser
        from backend.services.candidate_service import create_candidate_from_parsed

        upload_path = RESUME_DIR / file.filename
        content = await file.read()
        upload_path.write_bytes(content)

        parser = ResumeParser()
        parsed = parser.parse(str(upload_path))

        candidate = create_candidate_from_parsed(db, parsed)

        doc_path = str(upload_path)
        from database.models import Document
        doc = Document(
            candidate_id=candidate.id,
            doc_type="resume",
            filename=file.filename,
            file_path=doc_path,
            is_base=True,
            version="base",
        )
        db.add(doc)
        db.commit()

        return {
            "candidate_id": candidate.id,
            "name": candidate.name,
            "email": candidate.email,
            "skills_found": len(candidate.skills),
            "experience_entries": len(candidate.experiences),
            "projects_found": len(candidate.projects),
            "years_of_experience": candidate.years_of_experience,
            "parsed_data": parsed,
        }
    except Exception as e:
        logger.error(f"Resume parse error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/candidates/{candidate_id}")
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    from backend.services.candidate_service import get_candidate_profile
    profile = get_candidate_profile(db, candidate_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return profile


@router.put("/candidates/{candidate_id}/preferences")
def update_preferences(
    candidate_id: int,
    preferences: CandidatePreferences,
    db: Session = Depends(get_db),
):
    from backend.services.candidate_service import update_candidate_preferences
    ok = update_candidate_preferences(db, candidate_id, preferences.dict(exclude_none=True))
    if not ok:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return {"status": "updated"}


# ─── Jobs ─────────────────────────────────────────────────────────────────────

@router.post("/jobs/search")
async def search_jobs(
    request: JobSearchRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    from job_search.collectors import JobCollectorEngine
    from backend.services.job_service import upsert_job

    collector = JobCollectorEngine(max_jobs_per_source=request.max_jobs)
    jobs_raw = collector.collect_all(
        query=request.query,
        location=request.location,
        sources=request.sources,
    )

    saved_count = 0
    for job_data in jobs_raw:
        try:
            upsert_job(db, job_data)
            saved_count += 1
        except Exception as e:
            logger.warning(f"Failed to save job: {e}")
    db.commit()

    return {
        "collected": len(jobs_raw),
        "saved": saved_count,
        "message": f"Collected {len(jobs_raw)} jobs from {len(set(j['source'] for j in jobs_raw))} sources",
    }


@router.post("/jobs/score")
def score_jobs(request: ScoreRequest, db: Session = Depends(get_db)):
    from backend.services.candidate_service import get_candidate_profile
    from backend.services.job_service import update_job_scores
    from job_matcher.scorer import JobScorer

    candidate = get_candidate_profile(db, request.candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    scorer = JobScorer()
    jobs = db.query(Job).filter(Job.match_score == 0.0).all()
    scored_count = 0

    for job in jobs:
        job_dict = {
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "is_remote": job.is_remote,
            "description": job.description or "",
            "requirements": job.requirements or "",
            "required_skills": job.required_skills or [],
        }
        score_result = scorer.score_job(candidate, job_dict)
        if score_result["overall_score"] >= request.min_score:
            update_job_scores(db, job.id, score_result)
            scored_count += 1

    db.commit()
    return {"scored": scored_count, "total_jobs": len(jobs)}


@router.get("/jobs")
def list_jobs(
    min_score: float = 0.0,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    from sqlalchemy import desc
    query = db.query(Job).filter(Job.match_score >= min_score)
    if status:
        query = query.filter(Job.status == status)
    total = query.count()
    jobs = query.order_by(desc(Job.match_score)).offset(offset).limit(limit).all()

    return {
        "total": total,
        "jobs": [
            {
                "id": j.id,
                "company": j.company,
                "title": j.title,
                "location": j.location,
                "is_remote": j.is_remote,
                "match_score": round(j.match_score * 100, 1),
                "skill_score": round(j.skill_score * 100, 1),
                "source": j.source,
                "apply_url": j.apply_url,
                "status": j.status,
                "required_skills": j.required_skills or [],
                "posted_date": str(j.posted_date) if j.posted_date else None,
            }
            for j in jobs
        ],
    }


@router.get("/jobs/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "id": job.id,
        "company": job.company,
        "title": job.title,
        "location": job.location,
        "is_remote": job.is_remote,
        "job_type": job.job_type,
        "description": job.description,
        "requirements": job.requirements,
        "required_skills": job.required_skills or [],
        "nice_to_have_skills": job.nice_to_have_skills or [],
        "apply_url": job.apply_url,
        "match_score": round(job.match_score * 100, 1) if job.match_score else 0,
        "skill_score": round(job.skill_score * 100, 1) if job.skill_score else 0,
        "top_keywords": job.top_keywords or [],
        "ats_keywords": job.ats_keywords or [],
        "source": job.source,
        "status": job.status,
        "posted_date": str(job.posted_date) if job.posted_date else None,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
    }


# ─── Applications ─────────────────────────────────────────────────────────────

@router.post("/applications/generate-documents/{job_id}")
def generate_documents(
    job_id: int,
    candidate_id: int,
    db: Session = Depends(get_db),
):
    from backend.services.candidate_service import get_candidate_profile
    from resume_generator.generator import generate_resume
    from cover_letter.generator import save_cover_letter
    from config.settings import GENERATED_RESUME_DIR, COVER_LETTER_DIR

    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    candidate = get_candidate_profile(db, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    job_dict = {
        "title": job.title,
        "company": job.company,
        "required_skills": job.required_skills or [],
        "ats_keywords": job.ats_keywords or [],
        "matched_skills": [],
        "is_remote": job.is_remote,
        "location": job.location,
    }

    resume_path = generate_resume(
        candidate, job_dict,
        output_dir=str(GENERATED_RESUME_DIR),
        format="txt",
    )
    cover_letter_path = save_cover_letter(
        candidate, job_dict,
        output_dir=str(COVER_LETTER_DIR),
    )

    return {
        "resume_path": resume_path,
        "cover_letter_path": cover_letter_path,
        "job_id": job_id,
        "candidate_id": candidate_id,
    }


@router.get("/applications")
def list_applications(
    candidate_id: int,
    db: Session = Depends(get_db),
):
    from backend.services.job_service import get_applications_with_details
    return get_applications_with_details(db, candidate_id)


@router.put("/applications/{application_id}/status")
def update_application_status(
    application_id: int,
    update: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
):
    from backend.services.job_service import update_application_status
    ok = update_application_status(db, application_id, update.status, notes=update.notes)
    if not ok:
        raise HTTPException(status_code=404, detail="Application not found")
    db.commit()
    return {"status": "updated"}


# ─── Analytics ────────────────────────────────────────────────────────────────

@router.get("/analytics/{candidate_id}")
def get_analytics(candidate_id: int, db: Session = Depends(get_db)):
    from analytics.engine import AnalyticsEngine
    from backend.services.job_service import get_applications_with_details

    apps = get_applications_with_details(db, candidate_id)
    engine = AnalyticsEngine()
    stats = engine.process_applications(apps)
    return stats


@router.get("/analytics/{candidate_id}/report")
def get_report(candidate_id: int, db: Session = Depends(get_db)):
    from analytics.engine import AnalyticsEngine
    from backend.services.job_service import get_applications_with_details

    apps = get_applications_with_details(db, candidate_id)
    engine = AnalyticsEngine()
    report = engine.generate_report(apps)
    return {"report": report}


# ─── Email Monitor ────────────────────────────────────────────────────────────

@router.post("/email/check")
def check_emails(
    candidate_id: int,
    since_days: int = 7,
    db: Session = Depends(get_db),
):
    from config.settings import EMAIL_USER, EMAIL_PASSWORD, EMAIL_HOST, EMAIL_PORT, EMAIL_USE_SSL
    from email_monitor.monitor import EmailMonitor
    from backend.services.job_service import get_applications_with_details, update_application_status
    from database.models import EmailEvent

    if not EMAIL_USER or not EMAIL_PASSWORD:
        raise HTTPException(status_code=400, detail="Email credentials not configured")

    apps = get_applications_with_details(db, candidate_id)
    monitor = EmailMonitor(
        email_user=EMAIL_USER,
        email_password=EMAIL_PASSWORD,
        imap_host=EMAIL_HOST,
        imap_port=EMAIL_PORT,
        use_ssl=EMAIL_USE_SSL,
    )

    events = monitor.check_emails(since_days=since_days, known_applications=apps)

    saved_events = []
    for evt in events:
        email_event = EmailEvent(
            application_id=evt.get("application_id"),
            email_subject=evt.get("email_subject", ""),
            email_from=evt.get("email_from", ""),
            email_date=evt.get("email_date"),
            event_type=evt.get("event_type", ""),
            raw_snippet=evt.get("raw_snippet", ""),
        )
        db.add(email_event)
        saved_events.append(evt)

        if evt.get("application_id") and evt.get("event_type") not in ("unknown", "viewed"):
            status_map = {
                "interview": ApplicationStatus.INTERVIEW,
                "assessment": ApplicationStatus.ASSESSMENT,
                "rejection": ApplicationStatus.REJECTED,
                "offer": ApplicationStatus.OFFER,
            }
            new_status = status_map.get(evt["event_type"])
            if new_status:
                update_application_status(db, evt["application_id"], new_status)

    db.commit()
    return {"events_found": len(events), "events": saved_events[:20]}


# ─── System ───────────────────────────────────────────────────────────────────

@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0",
    }


@router.get("/system/stats")
def system_stats(db: Session = Depends(get_db)):
    total_jobs = db.query(Job).count()
    scored_jobs = db.query(Job).filter(Job.match_score > 0).count()
    total_apps = db.query(Application).count()
    total_candidates = db.query(Candidate).count()

    return {
        "total_jobs": total_jobs,
        "scored_jobs": scored_jobs,
        "total_applications": total_apps,
        "total_candidates": total_candidates,
    }
