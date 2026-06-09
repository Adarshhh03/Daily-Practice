import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from cover_letter.generator import generate_cover_letter


CANDIDATE = {
    "name": "Alice Chen",
    "email": "alice@example.com",
    "phone": "+1-555-987-6543",
    "linkedin_url": "https://linkedin.com/in/alicechen",
    "years_of_experience": 5.0,
    "summary": "Full-stack engineer specializing in Python and React.",
    "skills": [
        {"skill_name": "Python", "category": "languages"},
        {"skill_name": "React", "category": "frameworks"},
        {"skill_name": "FastAPI", "category": "frameworks"},
    ],
    "experiences": [
        {
            "company": "TechStartup",
            "title": "Senior Engineer",
            "technologies": ["Python", "React", "PostgreSQL"],
            "duration_months": 30,
            "is_current": True,
            "description": "Led development of core product features",
        }
    ],
    "projects": [
        {
            "name": "Analytics Dashboard",
            "technologies": ["React", "Python", "Chart.js"],
            "description": "Real-time analytics platform",
            "highlights": ["50K+ daily users", "99.9% uptime"],
        }
    ],
}

JOB = {
    "title": "Senior Python Engineer",
    "company": "DataCorp",
    "location": "Remote",
    "is_remote": True,
    "required_skills": ["Python", "FastAPI", "React"],
    "matched_skills": ["Python", "FastAPI"],
}


def test_generate_standard():
    letter = generate_cover_letter(CANDIDATE, JOB, template_style="standard")
    assert "Alice Chen" in letter
    assert "DataCorp" in letter
    assert "Senior Python Engineer" in letter
    assert len(letter) > 200


def test_generate_startup():
    letter = generate_cover_letter(CANDIDATE, JOB, template_style="startup")
    assert "DataCorp" in letter
    assert len(letter) > 100


def test_generate_technical():
    letter = generate_cover_letter(CANDIDATE, JOB, template_style="technical")
    assert "DataCorp" in letter
    assert "Alice Chen" in letter


def test_letter_contains_skills():
    letter = generate_cover_letter(CANDIDATE, JOB, template_style="standard")
    assert "Python" in letter or "python" in letter.lower()


def test_letter_no_placeholders():
    letter = generate_cover_letter(CANDIDATE, JOB, template_style="standard")
    assert "{" not in letter and "}" not in letter


def test_letter_date_present():
    from datetime import datetime
    letter = generate_cover_letter(CANDIDATE, JOB, template_style="standard")
    year = str(datetime.now().year)
    assert year in letter


if __name__ == "__main__":
    letter = generate_cover_letter(CANDIDATE, JOB)
    print(letter)
