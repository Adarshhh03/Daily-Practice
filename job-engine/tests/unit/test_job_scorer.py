import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from job_matcher.scorer import (
    JobScorer, skill_match_score, experience_match_score,
    project_match_score, extract_tfidf_keywords, normalize_skill,
)


CANDIDATE = {
    "name": "Jane Engineer",
    "email": "jane@example.com",
    "years_of_experience": 4.0,
    "skills": [
        {"skill_name": "Python", "category": "languages"},
        {"skill_name": "React", "category": "frameworks"},
        {"skill_name": "Node.js", "category": "frameworks"},
        {"skill_name": "PostgreSQL", "category": "databases"},
        {"skill_name": "Docker", "category": "cloud"},
        {"skill_name": "AWS", "category": "cloud"},
    ],
    "experiences": [
        {
            "company": "TechCorp",
            "title": "Software Engineer",
            "technologies": ["python", "react", "postgresql"],
            "duration_months": 24,
            "is_current": True,
        }
    ],
    "projects": [
        {
            "name": "Web App",
            "technologies": ["React", "Node.js", "PostgreSQL"],
            "description": "Full-stack application",
        }
    ],
    "preferred_locations": ["San Francisco"],
    "remote_preference": "hybrid",
}

JOB_MATCHING = {
    "title": "Senior Software Engineer",
    "company": "StartupABC",
    "location": "San Francisco, CA",
    "is_remote": False,
    "description": "We need a Python developer with React experience. 3+ years required.",
    "requirements": "Python, React, PostgreSQL, Docker",
    "required_skills": ["Python", "React", "PostgreSQL", "Docker"],
    "experience_years_min": 3.0,
}

JOB_MISMATCH = {
    "title": "Java Developer",
    "company": "BigBank",
    "location": "New York, NY",
    "is_remote": False,
    "description": "Java Spring Boot developer with Oracle and COBOL experience.",
    "requirements": "Java, Spring Boot, Oracle, COBOL",
    "required_skills": ["Java", "Spring Boot", "Oracle", "COBOL"],
    "experience_years_min": 7.0,
}


def test_skill_match_perfect():
    score, matched, unmatched = skill_match_score(
        ["Python", "React", "PostgreSQL"],
        ["Python", "React", "PostgreSQL"],
    )
    assert score == 1.0
    assert len(unmatched) == 0


def test_skill_match_partial():
    score, matched, unmatched = skill_match_score(
        ["Python", "React"],
        ["Python", "React", "Java", "Go"],
    )
    assert 0.4 <= score <= 0.6
    assert "Python" in [m.lower() for m in matched] or len(matched) >= 2


def test_skill_match_synonym():
    score, matched, _ = skill_match_score(
        ["nodejs"],
        ["Node.js"],
    )
    assert score > 0


def test_experience_match_sufficient():
    score = experience_match_score(required_years=3.0, candidate_years=4.0)
    assert score == 1.0


def test_experience_match_insufficient():
    score = experience_match_score(required_years=5.0, candidate_years=2.0)
    assert score < 0.6


def test_experience_match_zero_required():
    score = experience_match_score(required_years=0.0, candidate_years=2.0)
    assert score == 1.0


def test_project_match():
    projects = [{"name": "App", "technologies": ["React", "Node.js", "PostgreSQL"]}]
    score = project_match_score(projects, ["React", "Node.js"])
    assert score > 0.5


def test_scorer_high_match():
    scorer = JobScorer()
    result = scorer.score_job(CANDIDATE, JOB_MATCHING)
    assert result["overall_score"] > 0.6
    assert result["skill_score"] > 0.5
    assert "top_keywords" in result
    assert "ats_keywords" in result


def test_scorer_low_match():
    scorer = JobScorer()
    result = scorer.score_job(CANDIDATE, JOB_MISMATCH)
    assert result["overall_score"] < 0.5


def test_scorer_score_range():
    scorer = JobScorer()
    result = scorer.score_job(CANDIDATE, JOB_MATCHING)
    for key in ["overall_score", "skill_score", "experience_score", "project_score", "location_score"]:
        assert 0.0 <= result[key] <= 1.0, f"{key} out of range: {result[key]}"


def test_scorer_rank_jobs():
    scorer = JobScorer()
    jobs = [JOB_MISMATCH, JOB_MATCHING]
    ranked = scorer.rank_jobs(CANDIDATE, jobs)
    assert ranked[0]["overall_score"] >= ranked[1]["overall_score"]


def test_normalize_skill():
    assert normalize_skill("reactjs") == "react"
    assert normalize_skill("nodejs") == "node.js"
    assert normalize_skill("postgres") == "postgresql"


def test_keyword_extraction():
    text = "Python developer with experience in Django REST API and PostgreSQL database management."
    keywords = extract_tfidf_keywords(text, top_n=5)
    assert isinstance(keywords, list)
    assert len(keywords) > 0


if __name__ == "__main__":
    scorer = JobScorer()
    result = scorer.score_job(CANDIDATE, JOB_MATCHING)
    print("Matching job score:", result)
    result2 = scorer.score_job(CANDIDATE, JOB_MISMATCH)
    print("Mismatching job score:", result2)
