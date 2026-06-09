import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from automation.form_filler import QuestionAnswerEngine


CANDIDATE = {
    "name": "John Smith",
    "email": "john@example.com",
    "phone": "+1-555-123-4567",
    "linkedin_url": "https://linkedin.com/in/johnsmith",
    "github_url": "https://github.com/johnsmith",
    "salary_min": 120000,
    "salary_max": 160000,
    "currency": "USD",
    "years_of_experience": 5.0,
    "notice_period_days": 30,
    "work_authorization": "US Citizen",
    "remote_preference": "hybrid",
    "willing_to_relocate": True,
    "location": "San Francisco, CA",
    "educations": [{"degree": "Bachelor's in Computer Science", "institution": "State University"}],
    "experiences": [
        {
            "company": "TechCo",
            "title": "Senior Engineer",
            "technologies": ["python", "react", "postgresql"],
            "duration_months": 36,
        },
        {
            "company": "Startup",
            "title": "Engineer",
            "technologies": ["python", "flask"],
            "duration_months": 24,
        },
    ],
}


def test_answer_name():
    qa = QuestionAnswerEngine(CANDIDATE)
    assert qa.answer_question("What is your full name?") == "John Smith"


def test_answer_email():
    qa = QuestionAnswerEngine(CANDIDATE)
    assert qa.answer_question("What is your email address?") == "john@example.com"


def test_answer_phone():
    qa = QuestionAnswerEngine(CANDIDATE)
    assert qa.answer_question("What is your phone number?") == "+1-555-123-4567"


def test_answer_linkedin():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("What is your LinkedIn URL?")
    assert "linkedin" in result.lower()


def test_answer_salary_range():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("What is your expected salary range?")
    assert "120" in result or "USD" in result


def test_answer_salary_single():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("What is your expected salary?")
    assert result.isdigit() or result.replace(",", "").isdigit() or len(result) > 0


def test_answer_years_experience():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("How many years of experience do you have?")
    assert result.isdigit()
    assert int(result) >= 1


def test_answer_python_experience():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("How many years of experience with Python?")
    assert result.isdigit()
    assert int(result) >= 1


def test_answer_notice_period():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("What is your notice period?")
    assert "month" in result.lower() or "week" in result.lower() or "day" in result.lower()


def test_answer_work_authorization():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("Are you authorized to work in the US?")
    assert "citizen" in result.lower() or "yes" in result.lower() or "authorized" in result.lower()


def test_answer_remote():
    qa = QuestionAnswerEngine(CANDIDATE)
    result = qa.answer_question("Are you open to remote work?")
    assert result in ("Yes", "Hybrid", "No")


def test_classify_salary_question():
    qa = QuestionAnswerEngine(CANDIDATE)
    category, _ = qa.classify_question("What are your salary expectations?")
    assert category == "salary"


def test_classify_authorization_question():
    qa = QuestionAnswerEngine(CANDIDATE)
    category, _ = qa.classify_question("Are you legally authorized to work in the United States?")
    assert category == "authorization"


def test_classify_location_question():
    qa = QuestionAnswerEngine(CANDIDATE)
    category, _ = qa.classify_question("Where are you currently located?")
    assert category == "location"


def test_skills_experience_map():
    qa = QuestionAnswerEngine(CANDIDATE)
    assert "python" in qa.skills_experience
    python_years = qa.skills_experience["python"]
    assert python_years > 0


if __name__ == "__main__":
    qa = QuestionAnswerEngine(CANDIDATE)
    questions = [
        "What is your full name?",
        "What is your email address?",
        "What are your salary expectations?",
        "How many years of experience do you have?",
        "How many years of experience with Python?",
        "What is your notice period?",
        "Are you authorized to work in the US?",
        "Are you open to remote work?",
    ]
    for q in questions:
        print(f"Q: {q}")
        print(f"A: {qa.answer_question(q)}\n")
