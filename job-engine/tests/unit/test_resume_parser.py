import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from resume_parser.parser import ResumeParser


SAMPLE_RESUME = """
John Developer
john.developer@email.com | +1-555-123-4567
linkedin.com/in/johndeveloper | github.com/johndeveloper

SUMMARY
Experienced software engineer with 5+ years building scalable web applications.

SKILLS
Python, JavaScript, TypeScript, React, Node.js, PostgreSQL, Docker, AWS

WORK EXPERIENCE

Senior Software Engineer | TechCorp Inc | Jan 2022 - Present
San Francisco, CA
• Built React dashboards used by 50K+ users
• Designed REST APIs with FastAPI and Python
• Managed PostgreSQL databases at scale

Software Engineer | StartupXYZ | Jun 2020 - Dec 2021
• Developed full-stack features using React and Node.js
• Deployed on AWS with Docker containers

EDUCATION

Bachelor of Science in Computer Science
State University | 2020
GPA: 3.8

PROJECTS

Job Search Engine
Technologies: Python, FastAPI, React, PostgreSQL, Redis
• Built autonomous job application system
• Integrated multiple job sources

CERTIFICATIONS
AWS Certified Developer - Associate - Amazon Web Services
"""


def test_extract_name():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert parsed["name"] == "John Developer"


def test_extract_email():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert parsed["email"] == "john.developer@email.com"


def test_extract_phone():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert "555" in parsed.get("phone", "") or parsed.get("phone", "") != ""


def test_extract_linkedin():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert "johndeveloper" in parsed.get("linkedin_url", "")


def test_extract_github():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert "johndeveloper" in parsed.get("github_url", "")


def test_extract_skills():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    skill_names = [s["skill_name"].lower() for s in parsed["skills"]]
    assert "python" in skill_names or "Python" in [s["skill_name"] for s in parsed["skills"]]
    assert len(parsed["skills"]) >= 4


def test_extract_experience():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert len(parsed["experiences"]) >= 1
    companies = [e["company"] for e in parsed["experiences"]]
    assert any("tech" in c.lower() for c in companies)


def test_extract_education():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert len(parsed["education"]) >= 1
    institutions = [e["institution"] for e in parsed["education"]]
    assert any("university" in i.lower() or "state" in i.lower() for i in institutions)


def test_extract_projects():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert len(parsed["projects"]) >= 1


def test_extract_certifications():
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    assert len(parsed["certifications"]) >= 1
    cert_names = [c["name"] for c in parsed["certifications"]]
    assert any("aws" in n.lower() for n in cert_names)


if __name__ == "__main__":
    parser = ResumeParser()
    parsed = parser.parse_text(SAMPLE_RESUME)
    import json
    print(json.dumps({k: v for k, v in parsed.items() if k != "raw_text"}, indent=2, default=str))
