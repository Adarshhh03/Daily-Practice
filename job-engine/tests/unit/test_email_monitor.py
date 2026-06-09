import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from email_monitor.monitor import classify_email, extract_company_from_email


def test_classify_interview():
    assert classify_email(
        "Interview Invitation - Software Engineer at TechCorp",
        "We would like to invite you for a technical interview next week.",
    ) == "interview"


def test_classify_rejection():
    assert classify_email(
        "Your application to AwesomeCo",
        "Unfortunately, we will not be moving forward with your application at this time.",
    ) == "rejection"


def test_classify_offer():
    assert classify_email(
        "Offer Letter - Senior Engineer",
        "We are pleased to offer you the position of Senior Engineer. Compensation package attached.",
    ) == "offer"


def test_classify_assessment():
    assert classify_email(
        "Coding Challenge - Backend Engineer",
        "Please complete the HackerRank assessment within 3 days.",
    ) == "assessment"


def test_classify_viewed():
    assert classify_email(
        "Application Received",
        "Thank you for applying to the Software Engineer position. We have received your application.",
    ) == "viewed"


def test_classify_unknown():
    result = classify_email("Newsletter", "Check out our latest blog post!")
    assert result == "unknown"


def test_extract_company_from_subject():
    company = extract_company_from_email(
        "noreply@greenhouse.io",
        "Your application to DataCorp",
        "Thank you for applying.",
    )
    assert company is not None


def test_extract_company_from_domain():
    company = extract_company_from_email(
        "hr@stripe.com",
        "Interview at Stripe",
        "We'd like to chat.",
    )
    assert company is not None
    assert "stripe" in company.lower()


def test_priority_offer_over_viewed():
    offer_result = classify_email(
        "Offer of Employment",
        "We are pleased to offer you the position. Base salary of $150,000.",
    )
    assert offer_result == "offer"


if __name__ == "__main__":
    tests = [
        ("Interview invite", "interview", classify_email("Interview Invitation", "We'd like to invite you for a technical interview.")),
        ("Rejection", "rejection", classify_email("Application Update", "Unfortunately, we will not be moving forward.")),
        ("Offer", "offer", classify_email("Offer Letter", "We are pleased to offer you the position.")),
        ("Assessment", "assessment", classify_email("Coding Test", "Please complete the HackerRank assessment.")),
    ]
    for name, expected, result in tests:
        status = "PASS" if result == expected else f"FAIL (got {result})"
        print(f"  {status}: {name}")
