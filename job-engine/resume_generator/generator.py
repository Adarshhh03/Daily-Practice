import re
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.colors import HexColor, black, white
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, HRFlowable,
        Table, TableStyle, KeepTogether
    )
    from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

try:
    from jinja2 import Environment, FileSystemLoader, Template
    JINJA2_AVAILABLE = True
except ImportError:
    JINJA2_AVAILABLE = False


RESUME_TEMPLATE_TEXT = """
{name}
{email} | {phone} | {location}
{linkedin} | {github}

PROFESSIONAL SUMMARY
{summary}

TECHNICAL SKILLS
{skills_section}

WORK EXPERIENCE
{experience_section}

PROJECTS
{projects_section}

EDUCATION
{education_section}

CERTIFICATIONS
{certifications_section}
""".strip()


class ResumeGeneratorText:
    """Generates plain-text ATS-optimized resumes without external dependencies."""

    def generate(
        self,
        candidate: Dict,
        job: Optional[Dict] = None,
        output_path: Optional[str] = None,
    ) -> str:
        ats_keywords = []
        matched_skills = []
        if job:
            ats_keywords = job.get("ats_keywords", [])
            matched_skills = [s.lower() for s in job.get("matched_skills", [])]

        skills = self._prioritize_skills(
            candidate.get("skills", []), matched_skills
        )
        projects = self._prioritize_projects(
            candidate.get("projects", []), job.get("required_skills", []) if job else []
        )

        skills_text = self._format_skills(skills)
        experience_text = self._format_experience(candidate.get("experiences", []))
        projects_text = self._format_projects(projects)
        education_text = self._format_education(candidate.get("educations", []))
        certifications_text = self._format_certifications(candidate.get("certifications", []))

        summary = self._customize_summary(
            candidate.get("summary", ""),
            job,
            skills[:5],
            ats_keywords,
        )

        text = f"""{candidate.get('name', '')}
{candidate.get('email', '')} | {candidate.get('phone', '')} | {candidate.get('location', '')}
{candidate.get('linkedin_url', '')} | {candidate.get('github_url', '')}

PROFESSIONAL SUMMARY
{summary}

TECHNICAL SKILLS
{skills_text}

WORK EXPERIENCE
{experience_text}

PROJECTS
{projects_text}

EDUCATION
{education_text}"""

        if certifications_text.strip():
            text += f"\n\nCERTIFICATIONS\n{certifications_text}"

        if output_path:
            Path(output_path).write_text(text, encoding="utf-8")
            logger.info(f"Text resume saved to {output_path}")

        return text

    def _prioritize_skills(self, skills: List[Dict], matched_skills: List[str]) -> List[Dict]:
        matched = [s for s in skills if s.get("skill_name", "").lower() in matched_skills]
        unmatched = [s for s in skills if s.get("skill_name", "").lower() not in matched_skills]
        return matched + unmatched

    def _prioritize_projects(self, projects: List[Dict], required_skills: List[str]) -> List[Dict]:
        if not required_skills:
            return projects
        required_lower = {s.lower() for s in required_skills}

        def project_score(p):
            techs = {t.lower() for t in p.get("technologies", [])}
            return len(techs & required_lower)

        return sorted(projects, key=project_score, reverse=True)

    def _format_skills(self, skills: List[Dict]) -> str:
        categories: Dict[str, List[str]] = {}
        for skill in skills:
            cat = skill.get("category", "other")
            name = skill.get("skill_name", "")
            categories.setdefault(cat, []).append(name)

        lines = []
        category_labels = {
            "languages": "Programming Languages",
            "frameworks": "Frameworks & Libraries",
            "databases": "Databases",
            "cloud": "Cloud & DevOps",
            "tools": "Tools & Technologies",
            "concepts": "Concepts & Methodologies",
            "other": "Other",
        }
        for cat, label in category_labels.items():
            if cat in categories and categories[cat]:
                lines.append(f"{label}: {', '.join(categories[cat])}")

        for cat, skills_list in categories.items():
            if cat not in category_labels and skills_list:
                lines.append(f"{cat.title()}: {', '.join(skills_list)}")

        return "\n".join(lines)

    def _format_experience(self, experiences: List[Dict]) -> str:
        lines = []
        for exp in experiences:
            start = exp.get("start_date", "")
            end = exp.get("end_date", "Present") if exp.get("is_current") else exp.get("end_date", "")
            date_range = f"{start} - {end}" if start else ""
            lines.append(f"\n{exp.get('title', '')} | {exp.get('company', '')} | {date_range}")
            if exp.get("location"):
                lines.append(f"Location: {exp['location']}")
            if exp.get("description"):
                for bullet in exp["description"].split("\n"):
                    if bullet.strip():
                        lines.append(f"  • {bullet.strip()}")
        return "\n".join(lines).strip()

    def _format_projects(self, projects: List[Dict]) -> str:
        lines = []
        for proj in projects:
            techs = ", ".join(proj.get("technologies", []))
            lines.append(f"\n{proj.get('name', '')}")
            if techs:
                lines.append(f"Technologies: {techs}")
            if proj.get("description"):
                lines.append(proj["description"])
            for highlight in proj.get("highlights", []):
                lines.append(f"  • {highlight}")
            if proj.get("github_url"):
                lines.append(f"GitHub: {proj['github_url']}")
        return "\n".join(lines).strip()

    def _format_education(self, educations: List[Dict]) -> str:
        lines = []
        for edu in educations:
            degree = edu.get("degree", "")
            field = edu.get("field_of_study", "")
            degree_field = f"{degree} in {field}" if field else degree
            end = edu.get("end_date", "")
            lines.append(f"\n{edu.get('institution', '')}")
            if degree_field:
                lines.append(degree_field)
            if end:
                lines.append(str(end))
            if edu.get("gpa"):
                lines.append(f"GPA: {edu['gpa']}")
        return "\n".join(lines).strip()

    def _format_certifications(self, certifications: List[Dict]) -> str:
        lines = []
        for cert in certifications:
            issuer = f" - {cert['issuer']}" if cert.get("issuer") else ""
            lines.append(f"  • {cert.get('name', '')}{issuer}")
        return "\n".join(lines)

    def _customize_summary(
        self,
        base_summary: str,
        job: Optional[Dict],
        top_skills: List[Dict],
        ats_keywords: List[str],
    ) -> str:
        if not base_summary and not job:
            return ""

        if not job:
            return base_summary

        role = job.get("title", "")
        company = job.get("company", "")
        skills_str = ", ".join([s.get("skill_name", "") for s in top_skills[:3]])

        if base_summary:
            return base_summary

        return (
            f"Results-driven {role} with expertise in {skills_str}. "
            f"Passionate about building scalable solutions and delivering business value. "
            f"{"Seeking to contribute to " + company + '.' if company else ''}"
        ).strip()


class ResumeGeneratorPDF:
    """Generates PDF resumes using ReportLab."""

    PRIMARY_COLOR = HexColor("#1a365d")
    ACCENT_COLOR = HexColor("#2b6cb0")
    TEXT_COLOR = HexColor("#2d3748")
    LIGHT_GRAY = HexColor("#f7fafc")
    BORDER_COLOR = HexColor("#e2e8f0")

    def __init__(self):
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab is required for PDF generation. Install with: pip install reportlab")

    def generate(
        self,
        candidate: Dict,
        job: Optional[Dict] = None,
        output_path: str = "resume.pdf",
    ) -> str:
        text_gen = ResumeGeneratorText()
        matched_skills_lower = []
        if job:
            matched_skills_lower = [s.lower() for s in job.get("matched_skills", [])]

        skills = text_gen._prioritize_skills(candidate.get("skills", []), matched_skills_lower)
        projects = text_gen._prioritize_projects(
            candidate.get("projects", []),
            job.get("required_skills", []) if job else [],
        )
        summary = text_gen._customize_summary(
            candidate.get("summary", ""),
            job,
            skills[:5],
            job.get("ats_keywords", []) if job else [],
        )

        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
        )

        styles = self._build_styles()
        story = []

        story.extend(self._build_header(candidate, styles))
        if summary:
            story.extend(self._build_section("Professional Summary", [summary], styles, is_paragraph=True))
        story.extend(self._build_skills_section(skills, styles))
        story.extend(self._build_experience_section(candidate.get("experiences", []), styles))
        story.extend(self._build_projects_section(projects, styles))
        story.extend(self._build_education_section(candidate.get("educations", []), styles))
        certs = candidate.get("certifications", [])
        if certs:
            cert_texts = [f"{c.get('name', '')}{(' - ' + c['issuer']) if c.get('issuer') else ''}" for c in certs]
            story.extend(self._build_section("Certifications", cert_texts, styles))

        doc.build(story)
        logger.info(f"PDF resume saved to {output_path}")
        return output_path

    def _build_styles(self) -> Dict:
        base = getSampleStyleSheet()
        return {
            "name": ParagraphStyle(
                "name",
                parent=base["Normal"],
                fontSize=22,
                fontName="Helvetica-Bold",
                textColor=self.PRIMARY_COLOR,
                spaceAfter=2,
            ),
            "contact": ParagraphStyle(
                "contact",
                parent=base["Normal"],
                fontSize=9,
                textColor=self.TEXT_COLOR,
                spaceAfter=8,
            ),
            "section_heading": ParagraphStyle(
                "section_heading",
                parent=base["Normal"],
                fontSize=11,
                fontName="Helvetica-Bold",
                textColor=self.PRIMARY_COLOR,
                spaceBefore=10,
                spaceAfter=4,
                borderPad=2,
            ),
            "job_title": ParagraphStyle(
                "job_title",
                parent=base["Normal"],
                fontSize=10,
                fontName="Helvetica-Bold",
                textColor=self.TEXT_COLOR,
            ),
            "company_date": ParagraphStyle(
                "company_date",
                parent=base["Normal"],
                fontSize=9,
                textColor=self.ACCENT_COLOR,
                spaceAfter=2,
            ),
            "body": ParagraphStyle(
                "body",
                parent=base["Normal"],
                fontSize=9,
                textColor=self.TEXT_COLOR,
                spaceAfter=2,
                leading=14,
            ),
            "bullet": ParagraphStyle(
                "bullet",
                parent=base["Normal"],
                fontSize=9,
                textColor=self.TEXT_COLOR,
                leftIndent=12,
                spaceAfter=1,
                leading=13,
            ),
            "skill_category": ParagraphStyle(
                "skill_category",
                parent=base["Normal"],
                fontSize=9,
                fontName="Helvetica-Bold",
                textColor=self.TEXT_COLOR,
            ),
        }

    def _build_header(self, candidate: Dict, styles: Dict) -> list:
        elements = []
        elements.append(Paragraph(candidate.get("name", "Your Name"), styles["name"]))

        contact_parts = []
        if candidate.get("email"):
            contact_parts.append(candidate["email"])
        if candidate.get("phone"):
            contact_parts.append(candidate["phone"])
        if candidate.get("location"):
            contact_parts.append(candidate["location"])
        if candidate.get("linkedin_url"):
            contact_parts.append(candidate["linkedin_url"])
        if candidate.get("github_url"):
            contact_parts.append(candidate["github_url"])
        if candidate.get("portfolio_url"):
            contact_parts.append(candidate["portfolio_url"])

        elements.append(Paragraph(" | ".join(contact_parts), styles["contact"]))
        elements.append(HRFlowable(width="100%", thickness=2, color=self.PRIMARY_COLOR, spaceAfter=8))
        return elements

    def _build_section(self, title: str, items: List[str], styles: Dict, is_paragraph: bool = False) -> list:
        elements = []
        elements.append(Paragraph(title.upper(), styles["section_heading"]))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=self.BORDER_COLOR, spaceAfter=4))
        for item in items:
            if is_paragraph:
                elements.append(Paragraph(item, styles["body"]))
            else:
                elements.append(Paragraph(f"• {item}", styles["bullet"]))
        return elements

    def _build_skills_section(self, skills: List[Dict], styles: Dict) -> list:
        elements = []
        elements.append(Paragraph("TECHNICAL SKILLS", styles["section_heading"]))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=self.BORDER_COLOR, spaceAfter=4))

        categories: Dict[str, List[str]] = {}
        order = ["languages", "frameworks", "databases", "cloud", "tools", "concepts", "other"]
        labels = {
            "languages": "Languages",
            "frameworks": "Frameworks & Libraries",
            "databases": "Databases",
            "cloud": "Cloud & DevOps",
            "tools": "Tools",
            "concepts": "Concepts",
            "other": "Other",
        }
        for skill in skills:
            cat = skill.get("category", "other")
            categories.setdefault(cat, []).append(skill.get("skill_name", ""))

        for cat in order:
            if cat in categories and categories[cat]:
                label = labels.get(cat, cat.title())
                text = f"<b>{label}:</b> {', '.join(categories[cat])}"
                elements.append(Paragraph(text, styles["body"]))

        return elements

    def _build_experience_section(self, experiences: List[Dict], styles: Dict) -> list:
        elements = []
        if not experiences:
            return elements
        elements.append(Paragraph("WORK EXPERIENCE", styles["section_heading"]))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=self.BORDER_COLOR, spaceAfter=4))

        for exp in experiences:
            start = exp.get("start_date", "")
            end = "Present" if exp.get("is_current") else exp.get("end_date", "")
            date_str = f"{start} – {end}" if start else ""

            title_date = Table(
                [[
                    Paragraph(exp.get("title", ""), styles["job_title"]),
                    Paragraph(date_str, styles["company_date"]),
                ]],
                colWidths=["70%", "30%"],
            )
            title_date.setStyle(TableStyle([
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
            ]))
            elements.append(title_date)
            elements.append(Paragraph(
                f"{exp.get('company', '')}{(' | ' + exp['location']) if exp.get('location') else ''}",
                styles["company_date"],
            ))

            if exp.get("description"):
                for line in exp["description"].split("\n"):
                    if line.strip():
                        elements.append(Paragraph(f"• {line.strip()}", styles["bullet"]))
            elements.append(Spacer(1, 6))

        return elements

    def _build_projects_section(self, projects: List[Dict], styles: Dict) -> list:
        elements = []
        if not projects:
            return elements
        elements.append(Paragraph("PROJECTS", styles["section_heading"]))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=self.BORDER_COLOR, spaceAfter=4))

        for proj in projects:
            techs = ", ".join(proj.get("technologies", []))
            name_tech = f"<b>{proj.get('name', '')}</b>"
            if techs:
                name_tech += f" | <i>{techs}</i>"
            elements.append(Paragraph(name_tech, styles["body"]))
            if proj.get("description"):
                elements.append(Paragraph(proj["description"], styles["body"]))
            for h in proj.get("highlights", []):
                elements.append(Paragraph(f"• {h}", styles["bullet"]))
            if proj.get("github_url"):
                elements.append(Paragraph(proj["github_url"], styles["body"]))
            elements.append(Spacer(1, 4))

        return elements

    def _build_education_section(self, educations: List[Dict], styles: Dict) -> list:
        elements = []
        if not educations:
            return elements
        elements.append(Paragraph("EDUCATION", styles["section_heading"]))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=self.BORDER_COLOR, spaceAfter=4))

        for edu in educations:
            degree = edu.get("degree", "")
            field = edu.get("field_of_study", "")
            degree_text = f"{degree} in {field}" if (degree and field) else (degree or field)
            end = edu.get("end_date", "")
            elements.append(Paragraph(f"<b>{edu.get('institution', '')}</b>", styles["body"]))
            if degree_text:
                elements.append(Paragraph(degree_text, styles["body"]))
            row = []
            if end:
                row.append(str(end))
            if edu.get("gpa"):
                row.append(f"GPA: {edu['gpa']}")
            if row:
                elements.append(Paragraph(" | ".join(row), styles["company_date"]))
            elements.append(Spacer(1, 4))

        return elements


def generate_resume(
    candidate: Dict,
    job: Optional[Dict] = None,
    output_dir: str = "data/generated_resumes",
    format: str = "pdf",
) -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    company = re.sub(r"[^\w]", "_", job.get("company", "General") if job else "General")
    role = re.sub(r"[^\w]", "_", job.get("title", "Resume") if job else "Resume")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Resume_{company}_{role}_{timestamp}"

    if format == "pdf" and REPORTLAB_AVAILABLE:
        output_path = str(Path(output_dir) / f"{filename}.pdf")
        gen = ResumeGeneratorPDF()
        return gen.generate(candidate, job, output_path)
    else:
        output_path = str(Path(output_dir) / f"{filename}.txt")
        gen = ResumeGeneratorText()
        gen.generate(candidate, job, output_path)
        return output_path
