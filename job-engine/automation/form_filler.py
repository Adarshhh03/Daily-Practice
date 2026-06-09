import re
import time
import logging
import asyncio
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

PLAYWRIGHT_AVAILABLE = False
try:
    from playwright.async_api import async_playwright, Page, Locator, TimeoutError as PlaywrightTimeout
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    # Define stubs so type hints in method signatures don't cause NameError
    class Page:  # type: ignore
        pass
    class Locator:  # type: ignore
        pass
    class PlaywrightTimeout(Exception):  # type: ignore
        pass


QUESTION_CATEGORIES = {
    "salary": [
        r"(?i)(salary|compensation|pay|ctc|package|remuneration)",
        r"(?i)(expected|desired|current)\s+salary",
        r"(?i)how\s+much.*(expect|want|look)",
    ],
    "experience_years": [
        r"(?i)(years?\s+of\s+experience|experience\s+in\s+years?)",
        r"(?i)how\s+many\s+years",
        r"(?i)total\s+experience",
    ],
    "skill_experience": [
        r"(?i)years?\s+(?:of\s+)?(?:experience\s+(?:with|in|using))?\s*(\w+)",
        r"(?i)how\s+long\s+(?:have\s+you\s+(?:been\s+)?(?:working|using|working with))\s+(\w+)",
    ],
    "notice_period": [
        r"(?i)notice\s+period",
        r"(?i)how\s+soon\s+can\s+you\s+(join|start)",
        r"(?i)availability|available\s+to\s+start",
        r"(?i)earliest\s+start",
    ],
    "location": [
        r"(?i)(current\s+)?location|city",
        r"(?i)where\s+are\s+you",
        r"(?i)willing\s+to\s+(relocate|move)",
    ],
    "remote": [
        r"(?i)(prefer|comfortable|open)\s+to\s+(remote|work\s+from\s+home)",
        r"(?i)remote\s+(work|preference|only)",
    ],
    "authorization": [
        r"(?i)(work\s+)?authorization|visa\s+status|eligible\s+to\s+work",
        r"(?i)authorized\s+to\s+work",
        r"(?i)legally\s+authorized",
        r"(?i)(us|uk|eu|canada)\s+citizen",
        r"(?i)require\s+(visa|sponsorship)",
    ],
    "education": [
        r"(?i)(highest|level\s+of|education|degree|qualification)",
        r"(?i)(bachelor|master|phd|diploma)",
    ],
    "name": [
        r"(?i)(full\s+)?name",
        r"(?i)first\s+name|last\s+name",
        r"(?i)your\s+name",
    ],
    "email": [r"(?i)e[-\s]?mail"],
    "phone": [r"(?i)phone|mobile|contact\s+number"],
    "linkedin": [r"(?i)linkedin(\s+profile|\s+url)?"],
    "github": [r"(?i)github(\s+profile|\s+url)?"],
    "portfolio": [r"(?i)portfolio|personal\s+(website|site)"],
    "cover_letter": [r"(?i)cover\s+letter|additional\s+information|message"],
    "years_old": [r"(?i)age|how\s+old"],
    "gender": [r"(?i)gender|sex"],
    "ethnicity": [r"(?i)ethnicity|race|origin"],
    "disability": [r"(?i)disability|disabled"],
    "veteran": [r"(?i)veteran|military"],
    "referral": [r"(?i)how\s+did\s+you\s+(hear|find|learn)\s+about"],
}


class QuestionAnswerEngine:
    """Rule-based Q&A engine for application form questions."""

    def __init__(self, candidate_profile: Dict):
        self.profile = candidate_profile
        self.skills_experience = self._build_skills_experience_map()

    def _build_skills_experience_map(self) -> Dict[str, float]:
        skill_map = {}
        experiences = self.profile.get("experiences", [])
        for exp in experiences:
            techs = exp.get("technologies", [])
            duration = exp.get("duration_months", 0)
            years = duration / 12
            for tech in techs:
                tech_lower = tech.lower()
                skill_map[tech_lower] = skill_map.get(tech_lower, 0) + years
        return skill_map

    def classify_question(self, question_text: str) -> Tuple[str, Optional[str]]:
        for category, patterns in QUESTION_CATEGORIES.items():
            for pattern in patterns:
                m = re.search(pattern, question_text)
                if m:
                    extra = m.group(1) if m.lastindex else None
                    return category, extra
        return "unknown", None

    def answer_question(self, question_text: str, field_type: str = "text") -> str:
        category, extra = self.classify_question(question_text)

        handlers = {
            "name": self._answer_name,
            "email": self._answer_email,
            "phone": self._answer_phone,
            "linkedin": self._answer_linkedin,
            "github": self._answer_github,
            "portfolio": self._answer_portfolio,
            "salary": self._answer_salary,
            "experience_years": self._answer_experience_years,
            "skill_experience": lambda q, e: self._answer_skill_experience(q, e),
            "notice_period": self._answer_notice_period,
            "location": self._answer_location,
            "remote": self._answer_remote,
            "authorization": self._answer_authorization,
            "education": self._answer_education,
            "cover_letter": self._answer_cover_letter,
            "referral": self._answer_referral,
            "gender": self._answer_gender,
            "ethnicity": self._answer_ethnicity,
            "disability": self._answer_disability,
            "veteran": self._answer_veteran,
        }

        handler = handlers.get(category)
        if handler:
            if category == "skill_experience":
                return handler(question_text, extra)
            return handler(question_text)
        return ""

    def _answer_name(self, _: str) -> str:
        return self.profile.get("name", "")

    def _answer_email(self, _: str) -> str:
        return self.profile.get("email", "")

    def _answer_phone(self, _: str) -> str:
        return self.profile.get("phone", "")

    def _answer_linkedin(self, _: str) -> str:
        return self.profile.get("linkedin_url", "")

    def _answer_github(self, _: str) -> str:
        return self.profile.get("github_url", "")

    def _answer_portfolio(self, _: str) -> str:
        return self.profile.get("portfolio_url", self.profile.get("github_url", ""))

    def _answer_salary(self, question: str) -> str:
        salary_min = self.profile.get("salary_min", 0)
        salary_max = self.profile.get("salary_max", 0)
        currency = self.profile.get("currency", "USD")

        if salary_min and salary_max:
            if "range" in question.lower():
                return f"{currency} {salary_min:,} - {salary_max:,}"
            mid = (salary_min + salary_max) // 2
            return str(mid)
        elif salary_min:
            return str(salary_min)
        return ""

    def _answer_experience_years(self, _: str) -> str:
        years = self.profile.get("years_of_experience", 0)
        return str(int(years)) if years >= 1 else "1"

    def _answer_skill_experience(self, question: str, skill_hint: Optional[str]) -> str:
        if not skill_hint:
            patterns = [
                r"(?i)(?:experience\s+(?:with|in|using)\s+)(\w+)",
                r"(?i)(?:years?\s+(?:of\s+)?)(\w+)",
                r"(?i)(\w+)\s+(?:years?|experience)",
            ]
            for pattern in patterns:
                m = re.search(pattern, question)
                if m:
                    skill_hint = m.group(1)
                    break

        if skill_hint:
            years = self.skills_experience.get(skill_hint.lower(), 0)
            if years > 0:
                return str(int(years)) if years >= 1 else "1"

        return str(int(self.profile.get("years_of_experience", 1)))

    def _answer_notice_period(self, _: str) -> str:
        days = self.profile.get("notice_period_days", 30)
        if days == 0:
            return "Immediately"
        weeks = days // 7
        if weeks < 4:
            return f"{weeks} weeks"
        months = days // 30
        return f"{months} month{'s' if months > 1 else ''}"

    def _answer_location(self, question: str) -> str:
        if "relocat" in question.lower() or "move" in question.lower():
            return "Yes" if self.profile.get("willing_to_relocate") else "No"
        return self.profile.get("location", "")

    def _answer_remote(self, question: str) -> str:
        pref = self.profile.get("remote_preference", "hybrid")
        if "prefer" in question.lower() or "prefer" in question.lower():
            prefs = {"remote": "Yes", "hybrid": "Hybrid", "onsite": "No", "on-site": "No"}
            return prefs.get(pref, "Yes")
        return "Yes" if pref in ("remote", "hybrid") else "No"

    def _answer_authorization(self, _: str) -> str:
        return self.profile.get("work_authorization", "Yes, I am authorized to work")

    def _answer_education(self, _: str) -> str:
        educations = self.profile.get("educations", [])
        if educations:
            edu = educations[-1]
            degree = edu.get("degree", "")
            if degree:
                return degree
        return "Bachelor's Degree"

    def _answer_cover_letter(self, _: str) -> str:
        return ""

    def _answer_referral(self, _: str) -> str:
        return "Job Board"

    def _answer_gender(self, _: str) -> str:
        return "Prefer not to say"

    def _answer_ethnicity(self, _: str) -> str:
        return "Prefer not to say"

    def _answer_disability(self, _: str) -> str:
        return "No"

    def _answer_veteran(self, _: str) -> str:
        return "No"


class ApplicationFormFiller:
    """Playwright-based form filler for job applications."""

    def __init__(
        self,
        candidate_profile: Dict,
        headless: bool = True,
        timeout_ms: int = 30000,
    ):
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError("playwright is required. Install with: pip install playwright && playwright install")
        self.profile = candidate_profile
        self.qa_engine = QuestionAnswerEngine(candidate_profile)
        self.headless = headless
        self.timeout_ms = timeout_ms

    async def fill_application(
        self,
        job: Dict,
        resume_path: str,
        cover_letter_path: Optional[str] = None,
    ) -> Dict:
        result = {
            "success": False,
            "url": job.get("apply_url", ""),
            "steps_completed": [],
            "error": None,
            "form_data": {},
        }

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
            )
            page = await context.new_page()
            page.set_default_timeout(self.timeout_ms)

            try:
                apply_url = job.get("apply_url", "")
                if not apply_url:
                    raise ValueError("No apply URL provided")

                await page.goto(apply_url, wait_until="networkidle")
                result["steps_completed"].append("page_loaded")

                page_url = page.url
                if "greenhouse.io" in page_url or "boards.greenhouse" in page_url:
                    filled = await self._fill_greenhouse_form(page, job, resume_path, cover_letter_path)
                elif "lever.co" in page_url:
                    filled = await self._fill_lever_form(page, job, resume_path, cover_letter_path)
                elif "ashbyhq.com" in page_url:
                    filled = await self._fill_ashby_form(page, job, resume_path, cover_letter_path)
                else:
                    filled = await self._fill_generic_form(page, job, resume_path, cover_letter_path)

                result["form_data"] = filled
                result["steps_completed"].append("form_filled")
                result["success"] = True
                logger.info(f"Application form filled for {job.get('company')} - {job.get('title')}")

            except PlaywrightTimeout as e:
                result["error"] = f"Timeout: {str(e)}"
                logger.error(f"Timeout filling form: {e}")
            except Exception as e:
                result["error"] = str(e)
                logger.error(f"Error filling form: {e}")
            finally:
                await browser.close()

        return result

    async def _fill_greenhouse_form(
        self, page: Page, job: Dict, resume_path: str, cover_letter_path: Optional[str]
    ) -> Dict:
        filled = {}

        field_map = {
            "#first_name": self.profile.get("name", "").split()[0] if self.profile.get("name") else "",
            "#last_name": " ".join(self.profile.get("name", "").split()[1:]) if self.profile.get("name") else "",
            "#email": self.profile.get("email", ""),
            "#phone": self.profile.get("phone", ""),
            "#job_application_answers_attributes_0_text_value": str(self.profile.get("salary_min", "")),
        }

        for selector, value in field_map.items():
            if value:
                try:
                    elem = page.locator(selector)
                    if await elem.count() > 0:
                        await elem.fill(value)
                        filled[selector] = value
                except Exception:
                    pass

        if resume_path and Path(resume_path).exists():
            try:
                resume_input = page.locator("input[type='file'][name*='resume']").first
                if await resume_input.count() > 0:
                    await resume_input.set_input_files(resume_path)
                    filled["resume"] = resume_path
            except Exception as e:
                logger.warning(f"Could not upload resume: {e}")

        linkedin = self.profile.get("linkedin_url", "")
        if linkedin:
            try:
                linkedin_field = page.locator("input[name*='linkedin'], input[placeholder*='LinkedIn']").first
                if await linkedin_field.count() > 0:
                    await linkedin_field.fill(linkedin)
                    filled["linkedin"] = linkedin
            except Exception:
                pass

        await self._fill_custom_questions(page, filled)
        return filled

    async def _fill_lever_form(
        self, page: Page, job: Dict, resume_path: str, cover_letter_path: Optional[str]
    ) -> Dict:
        filled = {}

        field_map = {
            "input[name='name']": self.profile.get("name", ""),
            "input[name='email']": self.profile.get("email", ""),
            "input[name='phone']": self.profile.get("phone", ""),
            "input[name='urls[LinkedIn]']": self.profile.get("linkedin_url", ""),
            "input[name='urls[GitHub]']": self.profile.get("github_url", ""),
            "input[name='urls[Portfolio]']": self.profile.get("portfolio_url", ""),
        }

        for selector, value in field_map.items():
            if value:
                try:
                    elem = page.locator(selector).first
                    if await elem.count() > 0:
                        await elem.fill(value)
                        filled[selector] = value
                except Exception:
                    pass

        if resume_path and Path(resume_path).exists():
            try:
                file_input = page.locator("input[type='file']").first
                if await file_input.count() > 0:
                    await file_input.set_input_files(resume_path)
                    filled["resume"] = resume_path
            except Exception as e:
                logger.warning(f"Lever resume upload failed: {e}")

        await self._fill_custom_questions(page, filled)
        return filled

    async def _fill_ashby_form(
        self, page: Page, job: Dict, resume_path: str, cover_letter_path: Optional[str]
    ) -> Dict:
        filled = {}

        await page.wait_for_selector("form", timeout=10000)

        name_parts = self.profile.get("name", "").split(maxsplit=1)
        fields = {
            "input[placeholder*='First']": name_parts[0] if name_parts else "",
            "input[placeholder*='Last']": name_parts[1] if len(name_parts) > 1 else "",
            "input[type='email']": self.profile.get("email", ""),
            "input[type='tel']": self.profile.get("phone", ""),
        }

        for selector, value in fields.items():
            if value:
                try:
                    elem = page.locator(selector).first
                    if await elem.count() > 0:
                        await elem.fill(value)
                        filled[selector] = value
                except Exception:
                    pass

        if resume_path and Path(resume_path).exists():
            try:
                file_input = page.locator("input[type='file']").first
                if await file_input.count() > 0:
                    await file_input.set_input_files(resume_path)
                    filled["resume"] = resume_path
            except Exception as e:
                logger.warning(f"Ashby resume upload failed: {e}")

        await self._fill_custom_questions(page, filled)
        return filled

    async def _fill_generic_form(
        self, page: Page, job: Dict, resume_path: str, cover_letter_path: Optional[str]
    ) -> Dict:
        filled = {}

        common_selectors = {
            "name": ["input[name*='name'][name*='full']", "input[id*='full_name']", "input[placeholder*='Full Name']"],
            "email": ["input[type='email']", "input[name*='email']", "input[id*='email']"],
            "phone": ["input[type='tel']", "input[name*='phone']", "input[id*='phone']"],
            "linkedin": ["input[name*='linkedin']", "input[placeholder*='LinkedIn']"],
            "github": ["input[name*='github']", "input[placeholder*='GitHub']"],
        }

        profile_values = {
            "name": self.profile.get("name", ""),
            "email": self.profile.get("email", ""),
            "phone": self.profile.get("phone", ""),
            "linkedin": self.profile.get("linkedin_url", ""),
            "github": self.profile.get("github_url", ""),
        }

        for field_name, selectors in common_selectors.items():
            value = profile_values.get(field_name, "")
            if not value:
                continue
            for selector in selectors:
                try:
                    elem = page.locator(selector).first
                    if await elem.count() > 0:
                        await elem.fill(value)
                        filled[field_name] = value
                        break
                except Exception:
                    continue

        if resume_path and Path(resume_path).exists():
            try:
                file_inputs = page.locator("input[type='file']")
                count = await file_inputs.count()
                if count > 0:
                    await file_inputs.first.set_input_files(resume_path)
                    filled["resume"] = resume_path
            except Exception as e:
                logger.warning(f"Generic resume upload failed: {e}")

        await self._fill_custom_questions(page, filled)
        return filled

    async def _fill_custom_questions(self, page: Page, filled: Dict) -> None:
        try:
            labels = await page.locator("label").all()
            for label in labels:
                try:
                    label_text = await label.inner_text()
                    if not label_text or len(label_text) < 3:
                        continue

                    label_for = await label.get_attribute("for")
                    if not label_for:
                        continue

                    answer = self.qa_engine.answer_question(label_text)
                    if not answer:
                        continue

                    input_elem = page.locator(f"#{label_for}").first
                    if await input_elem.count() == 0:
                        continue

                    tag_name = await input_elem.evaluate("el => el.tagName.toLowerCase()")
                    input_type = await input_elem.get_attribute("type") or "text"

                    if tag_name == "select":
                        await self._fill_select(input_elem, answer)
                        filled[label_text[:50]] = answer
                    elif tag_name == "textarea":
                        await input_elem.fill(answer)
                        filled[label_text[:50]] = answer
                    elif input_type in ("text", "number", "email", "tel", "url"):
                        await input_elem.fill(answer)
                        filled[label_text[:50]] = answer
                    elif input_type == "radio":
                        await self._fill_radio(page, label_for, answer)
                        filled[label_text[:50]] = answer

                except Exception:
                    continue
        except Exception as e:
            logger.warning(f"Custom question filling error: {e}")

    async def _fill_select(self, select_elem: Locator, value: str) -> None:
        try:
            await select_elem.select_option(label=value)
            return
        except Exception:
            pass
        try:
            await select_elem.select_option(value=value)
            return
        except Exception:
            pass
        options = await select_elem.locator("option").all()
        value_lower = value.lower()
        for opt in options:
            opt_text = (await opt.inner_text()).lower()
            opt_val = (await opt.get_attribute("value") or "").lower()
            if value_lower in opt_text or value_lower in opt_val:
                await opt.click()
                return

    async def _fill_radio(self, page: Page, name: str, value: str) -> None:
        radios = page.locator(f"input[type='radio'][name='{name}']")
        count = await radios.count()
        value_lower = value.lower()
        for i in range(count):
            radio = radios.nth(i)
            radio_val = (await radio.get_attribute("value") or "").lower()
            radio_label = await page.locator(f"label[for='{await radio.get_attribute('id')}']").inner_text()
            if value_lower in radio_val or value_lower in radio_label.lower():
                await radio.click()
                return
