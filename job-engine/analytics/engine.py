import math
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, Counter

logger = logging.getLogger(__name__)


class BayesianSuccessTracker:
    """
    Tracks success rates for skills, companies, roles using Bayesian statistics.
    Uses Beta distribution: Beta(alpha, beta) where
    alpha = successes + prior, beta = failures + prior
    """

    PRIOR_ALPHA = 1.0
    PRIOR_BETA = 3.0

    def __init__(self):
        self.skill_stats: Dict[str, Dict] = {}
        self.company_stats: Dict[str, Dict] = {}
        self.role_stats: Dict[str, Dict] = {}
        self.source_stats: Dict[str, Dict] = {}

    def record_outcome(
        self,
        skills: List[str],
        company: str,
        role: str,
        source: str,
        outcome: str,
    ) -> None:
        is_positive = outcome in ("interview", "offer", "accepted")
        is_negative = outcome in ("rejected",)

        if not is_positive and not is_negative:
            return

        for skill in skills:
            self._update_stats(self.skill_stats, skill.lower(), is_positive)
        self._update_stats(self.company_stats, company.lower(), is_positive)
        self._update_stats(self.role_stats, role.lower(), is_positive)
        self._update_stats(self.source_stats, source.lower(), is_positive)

    def _update_stats(self, stats_dict: Dict, key: str, is_positive: bool) -> None:
        if key not in stats_dict:
            stats_dict[key] = {
                "applications": 0,
                "successes": 0,
                "failures": 0,
                "alpha": self.PRIOR_ALPHA,
                "beta": self.PRIOR_BETA,
            }
        entry = stats_dict[key]
        entry["applications"] += 1
        if is_positive:
            entry["successes"] += 1
            entry["alpha"] += 1
        else:
            entry["failures"] += 1
            entry["beta"] += 1

    def get_success_probability(self, stats_dict: Dict, key: str) -> float:
        entry = stats_dict.get(key.lower())
        if not entry:
            return self.PRIOR_ALPHA / (self.PRIOR_ALPHA + self.PRIOR_BETA)
        alpha = entry["alpha"]
        beta = entry["beta"]
        return alpha / (alpha + beta)

    def get_skill_weight(self, skill: str) -> float:
        p = self.get_success_probability(self.skill_stats, skill)
        base_p = self.PRIOR_ALPHA / (self.PRIOR_ALPHA + self.PRIOR_BETA)
        if base_p == 0:
            return 1.0
        ratio = p / base_p
        return max(0.5, min(2.0, ratio))

    def get_top_performing_skills(self, top_n: int = 10) -> List[Tuple[str, float]]:
        skills_with_data = [
            (skill, self.get_success_probability(self.skill_stats, skill))
            for skill in self.skill_stats
            if self.skill_stats[skill]["applications"] >= 3
        ]
        return sorted(skills_with_data, key=lambda x: x[1], reverse=True)[:top_n]


class AnalyticsEngine:
    def __init__(self):
        self.tracker = BayesianSuccessTracker()

    def process_applications(self, applications: List[Dict]) -> Dict:
        total = len(applications)
        if total == 0:
            return self._empty_stats()

        status_counts = Counter(app.get("status", "unknown") for app in applications)

        applied = sum(1 for app in applications if app.get("applied_at"))
        viewed = status_counts.get("viewed", 0)
        assessments = status_counts.get("assessment", 0)
        interviews = status_counts.get("interview", 0)
        offers = status_counts.get("offer", 0) + status_counts.get("accepted", 0)
        rejections = status_counts.get("rejected", 0)

        response_rate = (viewed + assessments + interviews + offers + rejections) / max(applied, 1)
        interview_rate = interviews / max(applied, 1)
        offer_rate = offers / max(applied, 1)

        for app in applications:
            status = app.get("status", "")
            if status in ("interview", "offer", "accepted", "rejected"):
                job = app.get("job", {})
                skills = [s.get("skill_name", "") for s in app.get("candidate_skills", [])]
                self.tracker.record_outcome(
                    skills=skills,
                    company=job.get("company", ""),
                    role=job.get("title", ""),
                    source=job.get("source", ""),
                    outcome=status,
                )

        apps_by_day = self._group_by_day(applications)
        apps_by_company = Counter(app.get("company", "Unknown") for app in applications)
        apps_by_role = Counter(app.get("title", "Unknown") for app in applications)
        apps_by_source = Counter(app.get("source", "Unknown") for app in applications)
        apps_by_status = dict(status_counts)

        top_skills = self.tracker.get_top_performing_skills()
        skill_weights = {
            skill: self.tracker.get_skill_weight(skill)
            for skill in self.tracker.skill_stats
        }

        avg_score = 0.0
        scored = [app for app in applications if app.get("match_score")]
        if scored:
            avg_score = sum(app["match_score"] for app in scored) / len(scored)

        return {
            "summary": {
                "total_applications": total,
                "applied": applied,
                "viewed": viewed,
                "assessments": assessments,
                "interviews": interviews,
                "offers": offers,
                "rejections": rejections,
                "response_rate": round(response_rate * 100, 1),
                "interview_rate": round(interview_rate * 100, 1),
                "offer_rate": round(offer_rate * 100, 1),
                "avg_match_score": round(avg_score * 100, 1),
            },
            "funnel": {
                "applied": applied,
                "viewed": viewed + assessments + interviews + offers + rejections,
                "assessment": assessments + interviews + offers,
                "interview": interviews + offers,
                "offer": offers,
            },
            "apps_by_day": apps_by_day,
            "apps_by_company": dict(apps_by_company.most_common(20)),
            "apps_by_role": dict(apps_by_role.most_common(20)),
            "apps_by_source": dict(apps_by_source.most_common(10)),
            "apps_by_status": apps_by_status,
            "top_performing_skills": [
                {"skill": s, "success_rate": round(r * 100, 1)}
                for s, r in top_skills
            ],
            "skill_weights": {k: round(v, 3) for k, v in skill_weights.items()},
        }

    def _group_by_day(self, applications: List[Dict]) -> Dict[str, int]:
        by_day: Dict[str, int] = defaultdict(int)
        for app in applications:
            applied_at = app.get("applied_at")
            if applied_at:
                if isinstance(applied_at, datetime):
                    day_key = applied_at.strftime("%Y-%m-%d")
                else:
                    day_key = str(applied_at)[:10]
                by_day[day_key] += 1
        return dict(sorted(by_day.items()))

    def _empty_stats(self) -> Dict:
        return {
            "summary": {
                "total_applications": 0,
                "applied": 0,
                "viewed": 0,
                "assessments": 0,
                "interviews": 0,
                "offers": 0,
                "rejections": 0,
                "response_rate": 0.0,
                "interview_rate": 0.0,
                "offer_rate": 0.0,
                "avg_match_score": 0.0,
            },
            "funnel": {"applied": 0, "viewed": 0, "assessment": 0, "interview": 0, "offer": 0},
            "apps_by_day": {},
            "apps_by_company": {},
            "apps_by_role": {},
            "apps_by_source": {},
            "apps_by_status": {},
            "top_performing_skills": [],
            "skill_weights": {},
        }

    def get_adjusted_scoring_weights(self, base_weights: Dict) -> Dict:
        weights = {**base_weights}

        if self.tracker.skill_stats:
            all_probs = [
                self.tracker.get_success_probability(self.tracker.skill_stats, s)
                for s in self.tracker.skill_stats
                if self.tracker.skill_stats[s]["applications"] >= 5
            ]
            if all_probs:
                avg_prob = sum(all_probs) / len(all_probs)
                if avg_prob > 0.3:
                    weights["skill_weight"] = min(0.50, weights.get("skill_weight", 0.40) * 1.1)
                elif avg_prob < 0.1:
                    weights["experience_weight"] = min(0.40, weights.get("experience_weight", 0.30) * 1.1)

        return weights

    def generate_report(self, applications: List[Dict]) -> str:
        stats = self.process_applications(applications)
        summary = stats["summary"]
        top_skills = stats["top_performing_skills"][:5]

        report = f"""
=== JOB SEARCH ENGINE - ANALYTICS REPORT ===
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}

OVERVIEW
--------
Total Applications:  {summary['total_applications']}
Applied:             {summary['applied']}
Viewed:              {summary['viewed']}
Assessments:         {summary['assessments']}
Interviews:          {summary['interviews']}
Offers:              {summary['offers']}
Rejections:          {summary['rejections']}
Avg Match Score:     {summary['avg_match_score']}%

CONVERSION RATES
----------------
Response Rate:       {summary['response_rate']}%
Interview Rate:      {summary['interview_rate']}%
Offer Rate:          {summary['offer_rate']}%

TOP PERFORMING SKILLS
---------------------
{chr(10).join(f"  {s['skill']}: {s['success_rate']}% success rate" for s in top_skills) or "  Not enough data yet"}

TOP COMPANIES (by applications)
--------------------------------
{chr(10).join(f"  {c}: {n}" for c, n in list(stats['apps_by_company'].items())[:5]) or "  None"}

TOP ROLES (by applications)
----------------------------
{chr(10).join(f"  {r}: {n}" for r, n in list(stats['apps_by_role'].items())[:5]) or "  None"}
""".strip()

        return report
