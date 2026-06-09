import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from datetime import datetime
from analytics.engine import AnalyticsEngine, BayesianSuccessTracker


SAMPLE_APPLICATIONS = [
    {"id": 1, "status": "applied", "match_score": 0.85, "applied_at": datetime(2024, 1, 10),
     "company": "TechCo", "title": "Engineer", "source": "greenhouse"},
    {"id": 2, "status": "interview", "match_score": 0.90, "applied_at": datetime(2024, 1, 11),
     "company": "StartupXYZ", "title": "Developer", "source": "lever"},
    {"id": 3, "status": "rejected", "match_score": 0.65, "applied_at": datetime(2024, 1, 12),
     "company": "BigCorp", "title": "Engineer", "source": "hn_jobs"},
    {"id": 4, "status": "offer", "match_score": 0.95, "applied_at": datetime(2024, 1, 13),
     "company": "GrowthCo", "title": "Senior Engineer", "source": "greenhouse"},
    {"id": 5, "status": "assessment", "match_score": 0.78, "applied_at": datetime(2024, 1, 14),
     "company": "ScaleCo", "title": "Backend Engineer", "source": "ashby"},
]


def test_empty_analytics():
    engine = AnalyticsEngine()
    stats = engine.process_applications([])
    assert stats["summary"]["total_applications"] == 0


def test_summary_counts():
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    summary = stats["summary"]
    assert summary["total_applications"] == 5
    assert summary["interviews"] == 1
    assert summary["offers"] == 1
    assert summary["rejections"] == 1
    assert summary["assessments"] == 1


def test_conversion_rates():
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    summary = stats["summary"]
    assert 0 <= summary["response_rate"] <= 100
    assert 0 <= summary["interview_rate"] <= 100
    assert 0 <= summary["offer_rate"] <= 100


def test_apps_by_source():
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    by_source = stats["apps_by_source"]
    assert "greenhouse" in by_source
    assert by_source["greenhouse"] == 2


def test_apps_by_company():
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    by_company = stats["apps_by_company"]
    assert len(by_company) == 5


def test_apps_by_day():
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    by_day = stats["apps_by_day"]
    assert len(by_day) > 0


def test_funnel():
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    funnel = stats["funnel"]
    assert funnel["applied"] >= funnel["interview"]
    assert funnel["interview"] >= funnel["offer"]


def test_report_generation():
    engine = AnalyticsEngine()
    report = engine.generate_report(SAMPLE_APPLICATIONS)
    assert "ANALYTICS REPORT" in report
    assert "Total Applications" in report
    assert "5" in report


def test_bayesian_tracker():
    tracker = BayesianSuccessTracker()
    tracker.record_outcome(["python", "react"], "TechCo", "Engineer", "greenhouse", "interview")
    tracker.record_outcome(["python", "java"], "OtherCo", "Dev", "lever", "rejected")

    p_python = tracker.get_success_probability(tracker.skill_stats, "python")
    assert 0 < p_python < 1

    weight = tracker.get_skill_weight("python")
    assert 0.5 <= weight <= 2.0


def test_bayesian_prior_without_data():
    tracker = BayesianSuccessTracker()
    p = tracker.get_success_probability(tracker.skill_stats, "nonexistent_skill")
    expected = tracker.PRIOR_ALPHA / (tracker.PRIOR_ALPHA + tracker.PRIOR_BETA)
    assert abs(p - expected) < 0.01


if __name__ == "__main__":
    engine = AnalyticsEngine()
    stats = engine.process_applications(SAMPLE_APPLICATIONS)
    print("Summary:", stats["summary"])
    print("Report:\n", engine.generate_report(SAMPLE_APPLICATIONS))
