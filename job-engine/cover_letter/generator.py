import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


COVER_LETTER_TEMPLATES = {
    "standard": """
{date}

Hiring Manager
{company}

Dear Hiring Manager,

I am excited to apply for the {role} position at {company}. With {years_experience} years of experience in {primary_domain} and a strong background in {top_skills}, I am confident I can make meaningful contributions to your team.

{matching_experience_paragraph}

{matching_projects_paragraph}

{closing_paragraph}

Thank you for considering my application. I look forward to the opportunity to discuss how my skills and experience align with {company}'s goals.

Warm regards,
{name}
{email}
{phone}
{linkedin}
""".strip(),

    "startup": """
{date}

{company} Team

Hi {company} Team,

I came across the {role} opening and knew I had to apply. As someone who has worked with {top_skills}, I am particularly excited about the problems {company} is solving.

{matching_experience_paragraph}

{matching_projects_paragraph}

I thrive in fast-paced environments and love taking ownership of impactful projects. I would love to bring my expertise in {primary_domain} to {company}.

Looking forward to connecting,
{name}
{email}
{phone}
{linkedin}
""".strip(),

    "technical": """
{date}

Dear Hiring Manager,

I am applying for the {role} role at {company}. My technical skills in {top_skills} directly match your requirements.

Technical Highlights:
{technical_highlights}

{matching_projects_paragraph}

{matching_experience_paragraph}

I am eager to leverage my {years_experience}+ years of experience in {primary_domain} to contribute to {company}'s engineering goals.

Best regards,
{name}
{email}
{phone}
{linkedin}
""".strip(),
}


def _extract_primary_domain(skills: List[Dict], experiences: List[Dict]) -> str:
    if experiences:
        recent_exp = experiences[0]
        techs = recent_exp.get("technologies", [])
        if techs:
            return ", ".join(techs[:3])

    if skills:
        frameworks = [s for s in skills if s.get("category") in ("frameworks", "languages")]
        if frameworks:
            return ", ".join([s["skill_name"] for s in frameworks[:3]])
        return skills[0].get("skill_name", "software development")

    return "software development"


def _build_matching_experience_paragraph(experiences: List[Dict], job: Dict) -> str:
    if not experiences:
        return ""

    required_skills = {s.lower() for s in job.get("required_skills", [])}
    best_exp = None
    best_score = 0

    for exp in experiences:
        techs = {t.lower() for t in exp.get("technologies", [])}
        score = len(techs & required_skills)
        if score > best_score:
            best_score = score
            best_exp = exp

    if not best_exp:
        best_exp = experiences[0]

    title = best_exp.get("title", "Software Engineer")
    company = best_exp.get("company", "my previous employer")
    duration = best_exp.get("duration_months", 0)
    years = round(duration / 12, 1) if duration else "several"
    techs = ", ".join(best_exp.get("technologies", [])[:4]) or "modern technologies"

    return (
        f"In my role as {title} at {company}, I spent {years} years working extensively with {techs}. "
        f"This experience gave me deep expertise in building scalable systems and delivering high-quality software."
    )


def _build_matching_projects_paragraph(projects: List[Dict], job: Dict) -> str:
    if not projects:
        return ""

    required_skills = {s.lower() for s in job.get("required_skills", [])}
    best_project = None
    best_score = 0

    for proj in projects:
        techs = {t.lower() for t in proj.get("technologies", [])}
        score = len(techs & required_skills)
        if score > best_score:
            best_score = score
            best_project = proj

    if not best_project:
        best_project = projects[0]

    name = best_project.get("name", "a key project")
    techs = ", ".join(best_project.get("technologies", [])[:4]) or "relevant technologies"
    description = best_project.get("description", "")[:150] or "delivering impactful results"

    return (
        f"One of my notable projects, {name}, was built using {techs}. "
        f"Through this work, I {description.lower() if description else 'gained valuable hands-on experience'}."
    )


def _build_technical_highlights(matched_skills: List[str], experiences: List[Dict]) -> str:
    highlights = []
    for skill in matched_skills[:5]:
        for exp in experiences[:3]:
            techs = [t.lower() for t in exp.get("technologies", [])]
            if skill.lower() in techs:
                highlights.append(f"• {skill}: Used in production at {exp.get('company', 'previous role')}")
                break
        else:
            highlights.append(f"• {skill}: Proficient")

    return "\n".join(highlights) if highlights else "• See resume for detailed technical background"


def _build_closing_paragraph(job: Dict, candidate: Dict) -> str:
    remote = job.get("is_remote", False)
    location = job.get("location", "")

    location_str = ""
    if remote:
        location_str = "I am also excited about the remote work flexibility this role offers."
    elif location:
        location_str = f"I am happy to work from {location}."

    years = candidate.get("years_of_experience", 0)
    return (
        f"With over {years} years of hands-on experience, I bring both technical depth and collaborative skills "
        f"that enable teams to ship reliable, maintainable software. {location_str}"
    ).strip()


def generate_cover_letter(
    candidate: Dict,
    job: Dict,
    template_style: str = "standard",
    output_path: Optional[str] = None,
) -> str:
    template_str = COVER_LETTER_TEMPLATES.get(template_style, COVER_LETTER_TEMPLATES["standard"])

    skills = candidate.get("skills", [])
    experiences = candidate.get("experiences", [])
    projects = candidate.get("projects", [])
    matched_skills = job.get("matched_skills", [])

    top_skills = ", ".join([
        (s.get("skill_name", "") if isinstance(s, dict) else s)
        for s in skills[:4]
    ]) if skills else "software development"

    primary_domain = _extract_primary_domain(skills, experiences)
    matching_exp = _build_matching_experience_paragraph(experiences, job)
    matching_proj = _build_matching_projects_paragraph(projects, job)
    technical_highlights = _build_technical_highlights(matched_skills, experiences)
    closing = _build_closing_paragraph(job, candidate)

    linkedin = candidate.get("linkedin_url", "")
    phone = candidate.get("phone", "")

    letter = template_str.format(
        date=datetime.now().strftime("%B %d, %Y"),
        company=job.get("company", "the Company"),
        role=job.get("title", "the Role"),
        name=candidate.get("name", ""),
        email=candidate.get("email", ""),
        phone=phone,
        linkedin=linkedin,
        years_experience=int(candidate.get("years_of_experience", 0)),
        primary_domain=primary_domain,
        top_skills=top_skills,
        matching_experience_paragraph=matching_exp,
        matching_projects_paragraph=matching_proj,
        technical_highlights=technical_highlights,
        closing_paragraph=closing,
    )

    letter = re.sub(r"\n{3,}", "\n\n", letter).strip()

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text(letter, encoding="utf-8")
        logger.info(f"Cover letter saved to {output_path}")

    return letter


def save_cover_letter(
    candidate: Dict,
    job: Dict,
    output_dir: str = "data/cover_letters",
    template_style: str = "standard",
) -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    company = re.sub(r"[^\w]", "_", job.get("company", "Company"))
    role = re.sub(r"[^\w]", "_", job.get("title", "Role"))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"CoverLetter_{company}_{role}_{timestamp}.txt"
    output_path = str(Path(output_dir) / filename)
    generate_cover_letter(candidate, job, template_style, output_path)
    return output_path
