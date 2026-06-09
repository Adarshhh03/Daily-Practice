import re
import math
from typing import Dict, List, Tuple, Optional
from collections import Counter
import logging

logger = logging.getLogger(__name__)

try:
    from rapidfuzz import fuzz, process
    RAPIDFUZZ_AVAILABLE = True
except ImportError:
    RAPIDFUZZ_AVAILABLE = False

SKLEARN_AVAILABLE = False
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
    SKLEARN_AVAILABLE = True
except Exception:
    pass

from resume_parser.parser import SKILL_SYNONYMS, ALL_SKILLS


SKILL_SYNONYMS_EXTENDED = {
    **SKILL_SYNONYMS,
    "react": ["reactjs", "react.js", "react js"],
    "node.js": ["nodejs", "node", "node js"],
    "javascript": ["js", "ecmascript", "es6", "es2015"],
    "typescript": ["ts"],
    "python": ["py"],
    "postgresql": ["postgres", "pg", "psql"],
    "mongodb": ["mongo"],
    "kubernetes": ["k8s"],
    "machine learning": ["ml", "deep learning"],
    "natural language processing": ["nlp"],
    "artificial intelligence": ["ai"],
    "continuous integration": ["ci", "ci/cd"],
    "continuous deployment": ["cd", "ci/cd"],
}


def normalize_skill(skill: str) -> str:
    skill_lower = skill.lower().strip()
    return SKILL_SYNONYMS.get(skill_lower, skill_lower)


def skill_match_score(candidate_skills: List[str], required_skills: List[str]) -> Tuple[float, List[str], List[str]]:
    if not required_skills:
        return 1.0, [], []

    normalized_candidate = {normalize_skill(s) for s in candidate_skills}
    normalized_required = [normalize_skill(s) for s in required_skills]

    matched = []
    unmatched = []

    for req_skill in normalized_required:
        found = False
        if req_skill in normalized_candidate:
            matched.append(req_skill)
            found = True
        else:
            if RAPIDFUZZ_AVAILABLE:
                best_match = process.extractOne(
                    req_skill,
                    list(normalized_candidate),
                    scorer=fuzz.ratio,
                    score_cutoff=80,
                )
                if best_match:
                    matched.append(req_skill)
                    found = True

            if not found:
                for synonym_group in SKILL_SYNONYMS_EXTENDED.values():
                    if isinstance(synonym_group, list):
                        normalized_group = [normalize_skill(s) for s in synonym_group]
                        if req_skill in normalized_group:
                            canonical = normalize_skill(synonym_group[0])
                            if canonical in normalized_candidate or any(
                                normalize_skill(s) in normalized_candidate for s in synonym_group
                            ):
                                matched.append(req_skill)
                                found = True
                                break

        if not found:
            unmatched.append(req_skill)

    score = len(matched) / len(normalized_required) if normalized_required else 1.0
    return score, matched, unmatched


def experience_match_score(required_years: float, candidate_years: float) -> float:
    if required_years <= 0:
        return 1.0
    if candidate_years >= required_years:
        return 1.0
    ratio = candidate_years / required_years
    return min(1.0, ratio * 1.2)


def project_match_score(candidate_projects: List[Dict], required_skills: List[str]) -> float:
    if not required_skills or not candidate_projects:
        return 0.5

    required_normalized = {normalize_skill(s) for s in required_skills}
    total_overlap = 0.0

    for project in candidate_projects:
        proj_techs = {normalize_skill(t) for t in project.get("technologies", [])}
        if not proj_techs:
            continue
        overlap = len(proj_techs & required_normalized) / max(len(required_normalized), 1)
        total_overlap = max(total_overlap, overlap)

    return min(1.0, total_overlap)


def location_match_score(job_location: str, candidate_locations: List[str], job_is_remote: bool, candidate_remote_pref: str) -> float:
    if job_is_remote:
        return 1.0

    if candidate_remote_pref == "remote":
        if job_is_remote:
            return 1.0
        return 0.5

    if not candidate_locations or not job_location:
        return 0.5

    job_loc_lower = job_location.lower()
    for loc in candidate_locations:
        if loc.lower() in job_loc_lower or job_loc_lower in loc.lower():
            return 1.0

    return 0.3


def extract_experience_years(text: str) -> Tuple[float, float]:
    patterns = [
        r"(\d+)\+?\s*(?:to|-)\s*(\d+)\s*(?:years?|yrs?)",
        r"(\d+)\+\s*(?:years?|yrs?)",
        r"(\d+)\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)",
        r"minimum\s+(\d+)\s*(?:years?|yrs?)",
        r"at\s+least\s+(\d+)\s*(?:years?|yrs?)",
    ]

    text_lower = text.lower()
    for pattern in patterns:
        match = re.search(pattern, text_lower)
        if match:
            groups = [g for g in match.groups() if g is not None]
            if len(groups) >= 2:
                return float(groups[0]), float(groups[1])
            elif len(groups) == 1:
                val = float(groups[0])
                return val, val + 3
    return 0.0, 99.0


def extract_tfidf_keywords(text: str, top_n: int = 20) -> List[str]:
    if not SKLEARN_AVAILABLE:
        return _extract_keywords_frequency(text, top_n)

    try:
        vectorizer = TfidfVectorizer(
            max_features=200,
            stop_words="english",
            ngram_range=(1, 2),
            min_df=1,
        )
        tfidf_matrix = vectorizer.fit_transform([text])
        feature_names = vectorizer.get_feature_names_out()
        scores = tfidf_matrix.toarray()[0]
        top_indices = scores.argsort()[-top_n:][::-1]
        return [feature_names[i] for i in top_indices if scores[i] > 0]
    except Exception:
        return _extract_keywords_frequency(text, top_n)


def _extract_keywords_frequency(text: str, top_n: int = 20) -> List[str]:
    stop_words = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "have", "has", "had", "do", "does", "did", "will", "would", "could",
        "should", "may", "might", "must", "can", "you", "we", "they", "he", "she",
        "it", "this", "that", "these", "those", "our", "your", "their",
        "not", "no", "nor", "so", "yet", "both", "either", "neither",
        "as", "if", "then", "than", "when", "while", "where", "who", "which",
        "what", "how", "why", "about", "above", "after", "before", "during",
        "through", "within", "without", "across", "between", "into", "up", "down",
        "out", "off", "over", "under", "again", "further", "any", "all", "each",
        "every", "both", "few", "more", "most", "other", "some", "such", "only",
        "own", "same", "than", "too", "very", "just", "because", "as", "until",
        "while", "also", "well", "able", "work", "working", "using", "use",
    }
    words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9.#+\-]{1,}\b", text.lower())
    freq = Counter(w for w in words if w not in stop_words and len(w) > 2)
    return [word for word, _ in freq.most_common(top_n)]


def extract_required_skills_from_jd(description: str) -> List[str]:
    found_skills = []
    text_lower = description.lower()

    for skill in ALL_SKILLS:
        canonical = SKILL_SYNONYMS.get(skill, skill)
        if re.search(r"\b" + re.escape(skill) + r"\b", text_lower):
            display = canonical.title() if len(canonical) > 3 else canonical.upper()
            if display not in found_skills:
                found_skills.append(display)

    return found_skills


class JobScorer:
    def __init__(
        self,
        skill_weight: float = 0.40,
        experience_weight: float = 0.30,
        project_weight: float = 0.20,
        location_weight: float = 0.10,
    ):
        self.skill_weight = skill_weight
        self.experience_weight = experience_weight
        self.project_weight = project_weight
        self.location_weight = location_weight

    def score_job(self, candidate_profile: Dict, job: Dict) -> Dict:
        candidate_skills = [s.get("skill_name", "") for s in candidate_profile.get("skills", [])]
        candidate_years = float(candidate_profile.get("years_of_experience", 0))
        candidate_projects = candidate_profile.get("projects", [])
        candidate_locations = candidate_profile.get("preferred_locations", [])
        remote_pref = candidate_profile.get("remote_preference", "hybrid")

        required_skills = job.get("required_skills", [])
        if not required_skills:
            required_skills = extract_required_skills_from_jd(
                job.get("description", "") + " " + job.get("requirements", "")
            )

        job_location = job.get("location", "")
        is_remote = job.get("is_remote", False) or "remote" in job_location.lower()

        exp_min, exp_max = extract_experience_years(
            job.get("description", "") + " " + job.get("requirements", "")
        )
        if job.get("experience_years_min"):
            exp_min = float(job["experience_years_min"])

        skill_score, matched_skills, unmatched_skills = skill_match_score(candidate_skills, required_skills)
        exp_score = experience_match_score(exp_min, candidate_years)
        proj_score = project_match_score(candidate_projects, required_skills)
        loc_score = location_match_score(job_location, candidate_locations, is_remote, remote_pref)

        overall_score = (
            self.skill_weight * skill_score
            + self.experience_weight * exp_score
            + self.project_weight * proj_score
            + self.location_weight * loc_score
        )

        full_text = f"{job.get('title', '')} {job.get('description', '')} {job.get('requirements', '')}"
        top_keywords = extract_tfidf_keywords(full_text, top_n=15)
        ats_keywords = list(set(matched_skills + required_skills[:10]))

        return {
            "overall_score": round(overall_score, 4),
            "skill_score": round(skill_score, 4),
            "experience_score": round(exp_score, 4),
            "project_score": round(proj_score, 4),
            "location_score": round(loc_score, 4),
            "matched_skills": matched_skills,
            "unmatched_skills": unmatched_skills,
            "required_skills": required_skills,
            "experience_required_min": exp_min,
            "experience_required_max": exp_max,
            "top_keywords": top_keywords,
            "ats_keywords": ats_keywords,
            "skill_coverage": round(skill_score, 4),
        }

    def rank_jobs(self, candidate_profile: Dict, jobs: List[Dict]) -> List[Dict]:
        scored_jobs = []
        for job in jobs:
            score_result = self.score_job(candidate_profile, job)
            job_copy = {**job, **score_result}
            scored_jobs.append(job_copy)

        scored_jobs.sort(key=lambda j: j["overall_score"], reverse=True)
        return scored_jobs
