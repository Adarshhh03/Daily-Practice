import logging
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from datetime import datetime

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from database.models import (
    Candidate, CandidateSkill, Experience, Education,
    Project, Certification, Document
)

logger = logging.getLogger(__name__)


def create_candidate_from_parsed(db: Session, parsed: Dict) -> Candidate:
    candidate = Candidate(
        name=parsed.get("name", ""),
        email=parsed.get("email", ""),
        phone=parsed.get("phone", ""),
        linkedin_url=parsed.get("linkedin_url", ""),
        github_url=parsed.get("github_url", ""),
        portfolio_url=parsed.get("portfolio_url", ""),
        summary=parsed.get("summary", ""),
        years_of_experience=parsed.get("years_of_experience", 0.0),
    )
    db.add(candidate)
    db.flush()

    for skill_data in parsed.get("skills", []):
        skill = CandidateSkill(
            candidate_id=candidate.id,
            skill_name=skill_data.get("skill_name", ""),
            category=skill_data.get("category", "other"),
            proficiency=skill_data.get("proficiency", "intermediate"),
            years=skill_data.get("years", 0.0),
        )
        db.add(skill)

    for exp_data in parsed.get("experiences", []):
        exp = Experience(
            candidate_id=candidate.id,
            company=exp_data.get("company", ""),
            title=exp_data.get("title", ""),
            location=exp_data.get("location", ""),
            is_current=exp_data.get("is_current", False),
            description=exp_data.get("description", ""),
            technologies=exp_data.get("technologies", []),
            duration_months=exp_data.get("duration_months", 0),
        )
        db.add(exp)

    for edu_data in parsed.get("education", []):
        edu = Education(
            candidate_id=candidate.id,
            institution=edu_data.get("institution", ""),
            degree=edu_data.get("degree", ""),
            field_of_study=edu_data.get("field_of_study", ""),
            gpa=edu_data.get("gpa"),
            description=edu_data.get("description", ""),
        )
        db.add(edu)

    for proj_data in parsed.get("projects", []):
        proj = Project(
            candidate_id=candidate.id,
            name=proj_data.get("name", ""),
            description=proj_data.get("description", ""),
            technologies=proj_data.get("technologies", []),
            url=proj_data.get("url", ""),
            github_url=proj_data.get("github_url", ""),
            highlights=proj_data.get("highlights", []),
        )
        db.add(proj)

    for cert_data in parsed.get("certifications", []):
        cert = Certification(
            candidate_id=candidate.id,
            name=cert_data.get("name", ""),
            issuer=cert_data.get("issuer", ""),
            credential_id=cert_data.get("credential_id", ""),
            url=cert_data.get("url", ""),
        )
        db.add(cert)

    db.commit()
    db.refresh(candidate)
    return candidate


def get_candidate_profile(db: Session, candidate_id: int) -> Optional[Dict]:
    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        return None

    return {
        "id": candidate.id,
        "name": candidate.name,
        "email": candidate.email,
        "phone": candidate.phone,
        "location": candidate.location,
        "linkedin_url": candidate.linkedin_url,
        "github_url": candidate.github_url,
        "portfolio_url": candidate.portfolio_url,
        "summary": candidate.summary,
        "years_of_experience": candidate.years_of_experience,
        "salary_min": candidate.salary_min,
        "salary_max": candidate.salary_max,
        "currency": candidate.currency,
        "notice_period_days": candidate.notice_period_days,
        "work_authorization": candidate.work_authorization,
        "remote_preference": candidate.remote_preference,
        "willing_to_relocate": candidate.willing_to_relocate,
        "preferred_locations": candidate.preferred_locations or [],
        "skills": [
            {
                "skill_name": s.skill_name,
                "category": s.category,
                "proficiency": s.proficiency,
                "years": s.years,
            }
            for s in candidate.skills
        ],
        "experiences": [
            {
                "id": e.id,
                "company": e.company,
                "title": e.title,
                "location": e.location,
                "start_date": str(e.start_date) if e.start_date else None,
                "end_date": str(e.end_date) if e.end_date else None,
                "is_current": e.is_current,
                "description": e.description,
                "technologies": e.technologies or [],
                "duration_months": e.duration_months,
            }
            for e in candidate.experiences
        ],
        "educations": [
            {
                "id": e.id,
                "institution": e.institution,
                "degree": e.degree,
                "field_of_study": e.field_of_study,
                "gpa": e.gpa,
                "end_date": str(e.end_date) if e.end_date else None,
            }
            for e in candidate.educations
        ],
        "projects": [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "technologies": p.technologies or [],
                "github_url": p.github_url,
                "url": p.url,
                "highlights": p.highlights or [],
            }
            for p in candidate.projects
        ],
        "certifications": [
            {
                "id": c.id,
                "name": c.name,
                "issuer": c.issuer,
            }
            for c in candidate.certifications
        ],
    }


def update_candidate_preferences(db: Session, candidate_id: int, preferences: Dict) -> bool:
    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        return False

    allowed_fields = [
        "salary_min", "salary_max", "currency", "notice_period_days",
        "work_authorization", "remote_preference", "willing_to_relocate",
        "preferred_locations", "location", "summary",
    ]
    for field in allowed_fields:
        if field in preferences:
            setattr(candidate, field, preferences[field])

    candidate.updated_at = datetime.utcnow()
    db.commit()
    return True
