import re
import time
import hashlib
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from urllib.parse import urlencode, quote_plus
import json

logger = logging.getLogger(__name__)

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate",
    "DNT": "1",
    "Connection": "keep-alive",
}


def make_session(max_retries: int = 3, backoff: float = 0.5):
    session = requests.Session()
    retry = Retry(
        total=max_retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(DEFAULT_HEADERS)
    return session


def make_job_id(source: str, title: str, company: str, url: str) -> str:
    content = f"{source}:{company}:{title}:{url}".lower()
    return hashlib.md5(content.encode()).hexdigest()[:16]


def parse_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d",
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S GMT",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str[:len(fmt)], fmt)
        except (ValueError, TypeError):
            continue
    return None


class BaseJobCollector:
    source_name = "base"

    def __init__(self, max_jobs: int = 50, delay_seconds: float = 1.0):
        self.max_jobs = max_jobs
        self.delay = delay_seconds
        self.session = make_session() if REQUESTS_AVAILABLE else None

    def collect(self, query: str, location: str = "", **kwargs) -> List[Dict]:
        raise NotImplementedError

    def _normalize_job(self, raw: Dict) -> Dict:
        return {
            "source": self.source_name,
            "external_id": raw.get("external_id", make_job_id(
                self.source_name, raw.get("title", ""), raw.get("company", ""), raw.get("apply_url", "")
            )),
            "company": raw.get("company", "Unknown"),
            "title": raw.get("title", ""),
            "location": raw.get("location", ""),
            "is_remote": raw.get("is_remote", False),
            "job_type": raw.get("job_type", "full-time"),
            "description": raw.get("description", ""),
            "requirements": raw.get("requirements", ""),
            "required_skills": raw.get("required_skills", []),
            "apply_url": raw.get("apply_url", ""),
            "company_website": raw.get("company_website", ""),
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "posted_date": raw.get("posted_date"),
            "status": "new",
        }


class GreenhouseCollector(BaseJobCollector):
    """Collects from Greenhouse ATS public job boards (no auth required)."""
    source_name = "greenhouse"

    POPULAR_COMPANIES = [
        "airbnb", "stripe", "notion", "figma", "vercel", "netlify",
        "hashicorp", "datadog", "snowflake", "databricks", "confluent",
        "grafana", "miro", "linear", "retool", "segment", "brex",
    ]

    def collect(self, query: str, location: str = "", companies: Optional[List[str]] = None, **kwargs) -> List[Dict]:
        if not REQUESTS_AVAILABLE or not BS4_AVAILABLE:
            logger.warning("requests or beautifulsoup4 not available")
            return []

        target_companies = companies or self.POPULAR_COMPANIES
        all_jobs = []

        for company in target_companies:
            if len(all_jobs) >= self.max_jobs:
                break
            try:
                jobs = self._fetch_company_jobs(company, query, location)
                all_jobs.extend(jobs)
                time.sleep(self.delay)
            except Exception as e:
                logger.warning(f"Greenhouse {company}: {e}")

        return all_jobs[: self.max_jobs]

    def _fetch_company_jobs(self, company: str, query: str, location: str) -> List[Dict]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs"
        resp = self.session.get(url, timeout=15)
        if resp.status_code != 200:
            return []

        data = resp.json()
        jobs_raw = data.get("jobs", [])
        jobs = []
        query_lower = query.lower()

        for j in jobs_raw:
            title = j.get("title", "")
            if query_lower and not any(
                term in title.lower() for term in query_lower.split()
            ):
                continue

            job_location = j.get("location", {}).get("name", "")
            if location and location.lower() not in job_location.lower():
                if "remote" not in job_location.lower():
                    continue

            description = ""
            try:
                detail_resp = self.session.get(
                    f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs/{j['id']}",
                    timeout=10,
                )
                if detail_resp.status_code == 200:
                    detail = detail_resp.json()
                    description = BeautifulSoup(detail.get("content", ""), "html.parser").get_text()
            except Exception:
                pass

            jobs.append(self._normalize_job({
                "external_id": f"greenhouse_{j['id']}",
                "company": company.title(),
                "title": title,
                "location": job_location,
                "is_remote": "remote" in job_location.lower(),
                "apply_url": j.get("absolute_url", ""),
                "description": description,
                "posted_date": parse_date(j.get("updated_at", "")),
            }))

        return jobs


class LeverCollector(BaseJobCollector):
    """Collects from Lever ATS public postings."""
    source_name = "lever"

    POPULAR_COMPANIES = [
        "netflix", "lyft", "reddit", "dropbox", "twitch", "zendesk",
        "carta", "gusto", "faire", "flexport", "plaid", "lattice",
    ]

    def collect(self, query: str, location: str = "", companies: Optional[List[str]] = None, **kwargs) -> List[Dict]:
        if not REQUESTS_AVAILABLE:
            return []

        target_companies = companies or self.POPULAR_COMPANIES
        all_jobs = []

        for company in target_companies:
            if len(all_jobs) >= self.max_jobs:
                break
            try:
                jobs = self._fetch_company_jobs(company, query, location)
                all_jobs.extend(jobs)
                time.sleep(self.delay)
            except Exception as e:
                logger.warning(f"Lever {company}: {e}")

        return all_jobs[: self.max_jobs]

    def _fetch_company_jobs(self, company: str, query: str, location: str) -> List[Dict]:
        url = f"https://api.lever.co/v0/postings/{company}?mode=json"
        resp = self.session.get(url, timeout=15)
        if resp.status_code != 200:
            return []

        postings = resp.json()
        if not isinstance(postings, list):
            return []

        jobs = []
        query_lower = query.lower()

        for p in postings:
            title = p.get("text", "")
            if query_lower and not any(
                term in title.lower() for term in query_lower.split()
            ):
                continue

            job_location = p.get("categories", {}).get("location", "")
            teams = p.get("categories", {}).get("team", "")

            description_html = p.get("description", "")
            description = BeautifulSoup(description_html, "html.parser").get_text() if BS4_AVAILABLE else description_html

            lists_html = " ".join([
                item.get("content", "")
                for item in p.get("lists", [])
            ])
            requirements = BeautifulSoup(lists_html, "html.parser").get_text() if BS4_AVAILABLE else lists_html

            jobs.append(self._normalize_job({
                "external_id": f"lever_{p.get('id', '')}",
                "company": company.title(),
                "title": title,
                "location": job_location,
                "is_remote": "remote" in job_location.lower(),
                "apply_url": p.get("hostedUrl", p.get("applyUrl", "")),
                "description": description,
                "requirements": requirements,
                "posted_date": datetime.fromtimestamp(p["createdAt"] / 1000) if p.get("createdAt") else None,
            }))

        return jobs


class AshbyCollector(BaseJobCollector):
    """Collects from Ashby ATS public job listings."""
    source_name = "ashby"

    POPULAR_COMPANIES = [
        "linear", "retool", "arc", "mercury", "ramp", "dbt-labs",
        "prefect", "airbyte", "metabase", "posthog",
    ]

    def collect(self, query: str, location: str = "", companies: Optional[List[str]] = None, **kwargs) -> List[Dict]:
        if not REQUESTS_AVAILABLE or not BS4_AVAILABLE:
            return []

        target_companies = companies or self.POPULAR_COMPANIES
        all_jobs = []

        for company in target_companies:
            if len(all_jobs) >= self.max_jobs:
                break
            try:
                jobs = self._fetch_company_jobs(company, query, location)
                all_jobs.extend(jobs)
                time.sleep(self.delay)
            except Exception as e:
                logger.warning(f"Ashby {company}: {e}")

        return all_jobs[: self.max_jobs]

    def _fetch_company_jobs(self, company: str, query: str, location: str) -> List[Dict]:
        url = f"https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobBoardWithTeams"
        payload = {
            "operationName": "ApiJobBoardWithTeams",
            "variables": {"organizationHostedJobsPageName": company},
            "query": """
            query ApiJobBoardWithTeams($organizationHostedJobsPageName: String!) {
                jobBoard: jobBoardWithTeams(organizationHostedJobsPageName: $organizationHostedJobsPageName) {
                    jobPostings {
                        id title locationName isRemote employmentType
                        descriptionHtml
                    }
                }
            }
            """,
        }
        resp = self.session.post(url, json=payload, timeout=15)
        if resp.status_code != 200:
            return []

        data = resp.json()
        postings = (
            data.get("data", {})
            .get("jobBoard", {})
            .get("jobPostings", [])
        )

        jobs = []
        query_lower = query.lower()

        for p in postings:
            title = p.get("title", "")
            if query_lower and not any(
                term in title.lower() for term in query_lower.split()
            ):
                continue

            description = BeautifulSoup(p.get("descriptionHtml", ""), "html.parser").get_text()

            jobs.append(self._normalize_job({
                "external_id": f"ashby_{p.get('id', '')}",
                "company": company.title(),
                "title": title,
                "location": p.get("locationName", ""),
                "is_remote": p.get("isRemote", False),
                "job_type": p.get("employmentType", "full-time"),
                "apply_url": f"https://jobs.ashbyhq.com/{company}/{p.get('id', '')}",
                "description": description,
            }))

        return jobs


class RemoteOKCollector(BaseJobCollector):
    """Collects remote jobs from RemoteOK JSON API (free, no auth)."""
    source_name = "remoteok"

    def collect(self, query: str, location: str = "", **kwargs) -> List[Dict]:
        if not REQUESTS_AVAILABLE:
            return []
        try:
            resp = self.session.get("https://remoteok.com/api", timeout=20)
            if resp.status_code != 200:
                return []
            data = resp.json()
            if not isinstance(data, list):
                return []
            jobs = []
            query_lower = query.lower()
            for item in data[1:]:
                if not isinstance(item, dict):
                    continue
                title = item.get("position", "")
                if query_lower and not any(
                    term in title.lower() or term in " ".join(item.get("tags", [])).lower()
                    for term in query_lower.split()
                ):
                    continue
                description = BeautifulSoup(item.get("description", ""), "html.parser").get_text() if BS4_AVAILABLE else item.get("description", "")
                tags = item.get("tags", [])
                jobs.append(self._normalize_job({
                    "external_id": f"remoteok_{item.get('id', '')}",
                    "company": item.get("company", ""),
                    "title": title,
                    "location": "Remote",
                    "is_remote": True,
                    "apply_url": item.get("url", f"https://remoteok.com/remote-jobs/{item.get('id', '')}"),
                    "description": description,
                    "required_skills": tags,
                    "salary_min": item.get("salary_min"),
                    "salary_max": item.get("salary_max"),
                    "posted_date": parse_date(item.get("date", "")),
                }))
                if len(jobs) >= self.max_jobs:
                    break
            return jobs
        except Exception as e:
            logger.warning(f"RemoteOK: {e}")
            return []


class HNJobsCollector(BaseJobCollector):
    """Collects from Hacker News Who's Hiring thread via Algolia API."""
    source_name = "hn_jobs"

    def collect(self, query: str, location: str = "", **kwargs) -> List[Dict]:
        if not REQUESTS_AVAILABLE:
            return []
        try:
            current_month = datetime.now().strftime("%B %Y")
            search_url = "https://hn.algolia.com/api/v1/search"
            params = {
                "query": f"Who is hiring {current_month}",
                "tags": "story",
                "restrictSearchableAttributes": "title",
            }
            resp = self.session.get(search_url, params=params, timeout=15)
            if resp.status_code != 200:
                return []
            hits = resp.json().get("hits", [])
            if not hits:
                return []
            story_id = hits[0].get("objectID")

            comments_url = "https://hn.algolia.com/api/v1/search"
            comment_params = {
                "tags": f"comment,story_{story_id}",
                "hitsPerPage": min(self.max_jobs * 2, 100),
            }
            if query:
                comment_params["query"] = query
            if location:
                comment_params["query"] = f"{comment_params.get('query', '')} {location}".strip()

            cr = self.session.get(comments_url, params=comment_params, timeout=15)
            if cr.status_code != 200:
                return []

            jobs = []
            for comment in cr.json().get("hits", []):
                text = BeautifulSoup(comment.get("comment_text", ""), "html.parser").get_text() if BS4_AVAILABLE else comment.get("comment_text", "")
                if not text or len(text) < 50:
                    continue

                company = self._extract_company(text)
                title = self._extract_title(text, query)
                url = self._extract_url(text)

                jobs.append(self._normalize_job({
                    "external_id": f"hn_{comment.get('objectID', '')}",
                    "company": company,
                    "title": title or f"{query} at {company}",
                    "location": self._extract_location(text, location),
                    "is_remote": "remote" in text.lower(),
                    "apply_url": url or f"https://news.ycombinator.com/item?id={comment.get('objectID', '')}",
                    "description": text[:2000],
                    "posted_date": parse_date(comment.get("created_at", "")),
                }))

                if len(jobs) >= self.max_jobs:
                    break
            return jobs
        except Exception as e:
            logger.warning(f"HN Jobs: {e}")
            return []

    def _extract_company(self, text: str) -> str:
        patterns = [
            r"^([A-Z][A-Za-z0-9\s&\-\.]+?)\s*\|",
            r"^([A-Z][A-Za-z0-9\s&\-\.]+?)\s*[-–]",
            r"^([A-Z][A-Za-z0-9\s&\-\.]+?)\s*\(",
        ]
        for pattern in patterns:
            m = re.match(pattern, text.strip())
            if m:
                return m.group(1).strip()[:100]
        words = text.split()
        return words[0] if words else "Unknown"

    def _extract_title(self, text: str, query: str) -> str:
        title_patterns = [
            r"(?:hiring|looking for|seeking)\s+(?:a\s+)?([A-Za-z\s\-]+(?:Engineer|Developer|Designer|Manager|Analyst|Scientist|Architect))",
            r"\|\s*([A-Za-z\s\-]+(?:Engineer|Developer|Designer|Manager|Analyst))",
        ]
        for pattern in title_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                return m.group(1).strip()[:100]
        return query or "Software Engineer"

    def _extract_url(self, text: str) -> str:
        urls = re.findall(r"https?://[^\s\)>\"']+", text)
        apply_urls = [u for u in urls if any(
            kw in u.lower() for kw in ["apply", "job", "career", "hire", "lever", "greenhouse", "ashby"]
        )]
        return apply_urls[0] if apply_urls else (urls[0] if urls else "")

    def _extract_location(self, text: str, default: str = "") -> str:
        if "remote" in text.lower():
            return "Remote"
        loc_patterns = [
            r"(?:location:|based in|office in|headquartered in)\s*([A-Za-z\s,]+?)(?:\.|,|\|)",
            r"\b([A-Z][a-z]+,\s*[A-Z]{2})\b",
            r"\b([A-Z][a-z]+,\s*[A-Z][a-z]+)\b",
        ]
        for pattern in loc_patterns:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                return m.group(1).strip()
        return default or "Unknown"


class JobCollectorEngine:
    def __init__(self, max_jobs_per_source: int = 50):
        self.max_jobs = max_jobs_per_source
        self.collectors = {
            "greenhouse": GreenhouseCollector(max_jobs),
            "lever": LeverCollector(max_jobs),
            "ashby": AshbyCollector(max_jobs),
            "remoteok": RemoteOKCollector(max_jobs),
            "hn_jobs": HNJobsCollector(max_jobs),
        }

    def collect_all(
        self,
        query: str,
        location: str = "",
        sources: Optional[List[str]] = None,
        **kwargs,
    ) -> List[Dict]:
        all_jobs = []
        active_sources = sources or list(self.collectors.keys())
        seen_ids = set()

        for source_name in active_sources:
            collector = self.collectors.get(source_name)
            if not collector:
                continue
            try:
                logger.info(f"Collecting from {source_name}...")
                jobs = collector.collect(query, location, **kwargs)
                for job in jobs:
                    job_id = job.get("external_id", "")
                    if job_id not in seen_ids:
                        seen_ids.add(job_id)
                        all_jobs.append(job)
                logger.info(f"{source_name}: collected {len(jobs)} jobs")
            except Exception as e:
                logger.error(f"Error collecting from {source_name}: {e}")

        logger.info(f"Total jobs collected: {len(all_jobs)}")
        return all_jobs
