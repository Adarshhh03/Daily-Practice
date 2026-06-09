import sys
import os
import logging
from datetime import datetime
from typing import Optional, Dict, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.triggers.cron import CronTrigger
    APSCHEDULER_AVAILABLE = True
except ImportError:
    APSCHEDULER_AVAILABLE = False

from config.settings import (
    JOB_SEARCH_INTERVAL_MINUTES,
    EMAIL_CHECK_INTERVAL_MINUTES,
    MIN_MATCH_SCORE,
    AUTO_APPLY_MIN_SCORE,
    MAX_JOBS_PER_SOURCE,
)
from backend.core.database import db_session
from database.models import Job, Application, Candidate, JobStatus, ApplicationStatus
from job_search.collectors import JobCollectorEngine
from job_matcher.scorer import JobScorer
from backend.services.candidate_service import get_candidate_profile
from backend.services.job_service import (
    upsert_job, update_job_scores, create_application, update_application_status
)
from resume_generator.generator import generate_resume
from cover_letter.generator import save_cover_letter
from analytics.engine import AnalyticsEngine


class JobEngineScheduler:
    def __init__(self, candidate_id: int = 1, search_queries: Optional[List[Dict]] = None):
        self.candidate_id = candidate_id
        self.search_queries = search_queries or [
            {"query": "Software Engineer", "location": ""},
            {"query": "Python Developer", "location": ""},
            {"query": "Full Stack Developer", "location": ""},
        ]
        self.scorer = JobScorer()
        self.analytics = AnalyticsEngine()
        self.scheduler = BackgroundScheduler() if APSCHEDULER_AVAILABLE else None

    def start(self):
        if not APSCHEDULER_AVAILABLE:
            logger.error("APScheduler not installed. Run: pip install apscheduler")
            return

        self.scheduler.add_job(
            self.run_job_search_cycle,
            trigger=IntervalTrigger(minutes=JOB_SEARCH_INTERVAL_MINUTES),
            id="job_search",
            name="Job Search Cycle",
            replace_existing=True,
        )
        self.scheduler.add_job(
            self.run_email_check,
            trigger=IntervalTrigger(minutes=EMAIL_CHECK_INTERVAL_MINUTES),
            id="email_check",
            name="Email Monitor",
            replace_existing=True,
        )
        self.scheduler.add_job(
            self.run_analytics,
            trigger=CronTrigger(hour=8, minute=0),
            id="daily_analytics",
            name="Daily Analytics Report",
            replace_existing=True,
        )

        self.scheduler.start()
        logger.info("Job Engine Scheduler started")
        logger.info(f"Job search: every {JOB_SEARCH_INTERVAL_MINUTES} minutes")
        logger.info(f"Email check: every {EMAIL_CHECK_INTERVAL_MINUTES} minutes")

        self.run_job_search_cycle()

    def stop(self):
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler stopped")

    def run_job_search_cycle(self):
        logger.info(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] Starting job search cycle")
        try:
            with db_session() as db:
                candidate = get_candidate_profile(db, self.candidate_id)
                if not candidate:
                    logger.error(f"Candidate {self.candidate_id} not found")
                    return

            collector = JobCollectorEngine(max_jobs_per_source=MAX_JOBS_PER_SOURCE)
            total_new = 0

            for search_config in self.search_queries:
                try:
                    jobs_raw = collector.collect_all(
                        query=search_config["query"],
                        location=search_config.get("location", ""),
                        sources=search_config.get("sources"),
                    )
                    with db_session() as db:
                        for job_data in jobs_raw:
                            try:
                                job = upsert_job(db, job_data)
                                if job.status == JobStatus.NEW:
                                    total_new += 1
                            except Exception as e:
                                logger.warning(f"Failed to save job: {e}")

                    logger.info(f"Collected {len(jobs_raw)} jobs for '{search_config['query']}'")
                except Exception as e:
                    logger.error(f"Collection error for '{search_config['query']}': {e}")

            logger.info(f"Total new jobs: {total_new}")

            self.run_scoring_cycle()

        except Exception as e:
            logger.error(f"Job search cycle error: {e}", exc_info=True)

    def run_scoring_cycle(self):
        logger.info("Starting scoring cycle")
        try:
            with db_session() as db:
                candidate = get_candidate_profile(db, self.candidate_id)
                if not candidate:
                    return

                unscored = db.query(Job).filter(Job.status == JobStatus.NEW).limit(200).all()
                scored_count = 0

                for job in unscored:
                    job_dict = {
                        "title": job.title,
                        "company": job.company,
                        "location": job.location,
                        "is_remote": job.is_remote,
                        "description": job.description or "",
                        "requirements": job.requirements or "",
                        "required_skills": job.required_skills or [],
                    }
                    score_result = self.scorer.score_job(candidate, job_dict)
                    update_job_scores(db, job.id, score_result)
                    scored_count += 1

            logger.info(f"Scored {scored_count} jobs")

        except Exception as e:
            logger.error(f"Scoring cycle error: {e}", exc_info=True)

    def run_document_generation_and_apply(self):
        logger.info("Checking jobs for auto-application")
        try:
            from config.settings import GENERATED_RESUME_DIR, COVER_LETTER_DIR

            with db_session() as db:
                candidate = get_candidate_profile(db, self.candidate_id)
                if not candidate:
                    return

                eligible_jobs = (
                    db.query(Job)
                    .filter(
                        Job.match_score >= AUTO_APPLY_MIN_SCORE,
                        Job.status == JobStatus.SCORED,
                    )
                    .limit(5)
                    .all()
                )

                for job in eligible_jobs:
                    try:
                        job_dict = {
                            "title": job.title,
                            "company": job.company,
                            "location": job.location,
                            "is_remote": job.is_remote,
                            "required_skills": job.required_skills or [],
                            "ats_keywords": job.ats_keywords or [],
                            "matched_skills": [],
                        }

                        resume_path = generate_resume(
                            candidate, job_dict,
                            output_dir=str(GENERATED_RESUME_DIR),
                            format="txt",
                        )
                        cover_path = save_cover_letter(
                            candidate, job_dict,
                            output_dir=str(COVER_LETTER_DIR),
                        )

                        app = create_application(db, self.candidate_id, job.id, job.match_score)
                        update_application_status(
                            db, app.id,
                            ApplicationStatus.PENDING,
                            resume_path=resume_path,
                            cover_letter_path=cover_path,
                        )

                        logger.info(f"Prepared application for {job.company} - {job.title} (score: {job.match_score:.2f})")

                    except Exception as e:
                        logger.error(f"Doc generation error for job {job.id}: {e}")

        except Exception as e:
            logger.error(f"Application preparation error: {e}", exc_info=True)

    def run_email_check(self):
        from config.settings import EMAIL_USER, EMAIL_PASSWORD, EMAIL_HOST, EMAIL_PORT, EMAIL_USE_SSL
        if not EMAIL_USER or not EMAIL_PASSWORD:
            return

        logger.info("Checking email for job responses")
        try:
            from email_monitor.monitor import EmailMonitor
            from backend.services.job_service import get_applications_with_details
            from database.models import EmailEvent

            with db_session() as db:
                apps = get_applications_with_details(db, self.candidate_id)

            monitor = EmailMonitor(
                email_user=EMAIL_USER,
                email_password=EMAIL_PASSWORD,
                imap_host=EMAIL_HOST,
                imap_port=EMAIL_PORT,
                use_ssl=EMAIL_USE_SSL,
            )

            events = monitor.check_emails(since_days=3, known_applications=apps)

            with db_session() as db:
                status_map = {
                    "interview": ApplicationStatus.INTERVIEW,
                    "assessment": ApplicationStatus.ASSESSMENT,
                    "rejection": ApplicationStatus.REJECTED,
                    "offer": ApplicationStatus.OFFER,
                }
                for evt in events:
                    email_event = EmailEvent(
                        application_id=evt.get("application_id"),
                        email_subject=evt.get("email_subject", ""),
                        email_from=evt.get("email_from", ""),
                        email_date=evt.get("email_date"),
                        event_type=evt.get("event_type", ""),
                        raw_snippet=evt.get("raw_snippet", ""),
                    )
                    db.add(email_event)
                    if evt.get("application_id") and evt.get("event_type") in status_map:
                        update_application_status(
                            db, evt["application_id"],
                            status_map[evt["event_type"]],
                        )

            logger.info(f"Email check complete: {len(events)} relevant events")

        except Exception as e:
            logger.error(f"Email check error: {e}", exc_info=True)

    def run_analytics(self):
        logger.info("Running daily analytics")
        try:
            with db_session() as db:
                from backend.services.job_service import get_applications_with_details
                apps = get_applications_with_details(db, self.candidate_id)

            report = self.analytics.generate_report(apps)
            logger.info(f"\n{report}")

            report_path = f"logs/analytics_{datetime.now().strftime('%Y%m%d')}.txt"
            with open(report_path, "w") as f:
                f.write(report)

        except Exception as e:
            logger.error(f"Analytics error: {e}", exc_info=True)


def run_once(candidate_id: int = 1, queries: Optional[List[Dict]] = None):
    scheduler = JobEngineScheduler(candidate_id=candidate_id, search_queries=queries)
    scheduler.run_job_search_cycle()
    scheduler.run_document_generation_and_apply()
    scheduler.run_analytics()


if __name__ == "__main__":
    import argparse
    import time

    parser = argparse.ArgumentParser(description="Job Engine Scheduler")
    parser.add_argument("--candidate-id", type=int, default=1)
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    args = parser.parse_args()

    queries = [
        {"query": "Software Engineer", "location": ""},
        {"query": "Python Developer", "location": ""},
        {"query": "Full Stack Developer", "location": ""},
    ]

    if args.once:
        run_once(candidate_id=args.candidate_id, queries=queries)
    else:
        sched = JobEngineScheduler(candidate_id=args.candidate_id, search_queries=queries)
        sched.start()
        try:
            while True:
                time.sleep(60)
        except (KeyboardInterrupt, SystemExit):
            sched.stop()
