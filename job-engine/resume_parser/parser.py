import re
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

# All heavy imports are lazy/conditional — never at module load time
SPACY_AVAILABLE = False
PDFPLUMBER_AVAILABLE = False
PYMUPDF_AVAILABLE = False
SKLEARN_AVAILABLE = False


def _try_import_spacy():
    global SPACY_AVAILABLE
    try:
        import spacy  # noqa: F401
        SPACY_AVAILABLE = True
    except Exception:
        pass


def _try_import_pdfplumber():
    global PDFPLUMBER_AVAILABLE
    try:
        import pdfplumber  # noqa: F401
        PDFPLUMBER_AVAILABLE = True
    except:  # noqa: E722 — catches pyo3 PanicException which isn't an Exception subclass
        pass


def _try_import_pymupdf():
    global PYMUPDF_AVAILABLE
    try:
        import fitz  # noqa: F401
        PYMUPDF_AVAILABLE = True
    except Exception:
        pass


def _try_import_sklearn():
    global SKLEARN_AVAILABLE
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: F401
        SKLEARN_AVAILABLE = True
    except Exception:
        pass


SKILL_DICTIONARY = {
    "languages": [
        "python", "javascript", "typescript", "java", "c++", "c#", "go", "rust",
        "ruby", "php", "swift", "kotlin", "scala", "r", "matlab", "perl",
        "bash", "shell", "powershell", "sql", "html", "css", "sass", "less",
        "dart", "elixir", "haskell", "lua", "groovy", "clojure",
    ],
    "frameworks": [
        "react", "reactjs", "react.js", "angular", "vue", "vuejs", "vue.js",
        "next.js", "nextjs", "nuxt", "svelte", "gatsby", "express", "expressjs",
        "fastapi", "flask", "django", "spring", "spring boot", "rails", "laravel",
        "nestjs", "node", "nodejs", "node.js", "asp.net", ".net core",
        "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy",
        "celery", "graphql", "rest", "grpc", "microservices",
    ],
    "databases": [
        "postgresql", "postgres", "mysql", "sqlite", "mongodb", "redis",
        "elasticsearch", "cassandra", "dynamodb", "firebase", "supabase",
        "neo4j", "influxdb", "clickhouse", "snowflake", "bigquery",
    ],
    "cloud": [
        "aws", "amazon web services", "gcp", "google cloud", "azure",
        "docker", "kubernetes", "k8s", "terraform", "ansible", "jenkins",
        "github actions", "gitlab ci", "circleci", "helm", "istio",
        "lambda", "ec2", "s3", "rds", "cloudfront", "vpc",
    ],
    "tools": [
        "git", "github", "gitlab", "bitbucket", "jira", "confluence",
        "webpack", "vite", "babel", "eslint", "prettier", "jest",
        "pytest", "selenium", "playwright", "cypress", "postman",
        "figma", "linux", "nginx", "apache", "rabbitmq", "kafka",
    ],
    "concepts": [
        "machine learning", "deep learning", "nlp", "computer vision",
        "data science", "data engineering", "devops", "devsecops", "mlops",
        "agile", "scrum", "tdd", "bdd", "ci/cd", "microservices",
        "system design", "distributed systems", "cloud native",
        "object oriented programming", "oop", "functional programming",
        "data structures", "algorithms", "api design", "restful api",
    ],
}

ALL_SKILLS = set()
for category_skills in SKILL_DICTIONARY.values():
    ALL_SKILLS.update([s.lower() for s in category_skills])

SKILL_SYNONYMS = {
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "reactjs": "react",
    "react.js": "react",
    "vuejs": "vue",
    "vue.js": "vue",
    "nodejs": "node.js",
    "node": "node.js",
    "expressjs": "express",
    "nextjs": "next.js",
    "k8s": "kubernetes",
    "pg": "postgresql",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "gcp": "google cloud",
    "aws": "amazon web services",
}

SECTION_PATTERNS = {
    "experience": r"(?i)(work\s+)?experience|employment\s+(history)?|professional\s+(background|history)|career\s+history",
    "education": r"(?i)education(al\s+background)?|academic\s+(background|qualifications?)|qualifications?",
    "skills": r"(?i)(technical\s+)?skills?|competenc(ies|y)|technologies?|tech\s+stack|expertise",
    "projects": r"(?i)projects?|personal\s+projects?|side\s+projects?",
    "certifications": r"(?i)certifications?|licenses?|credentials?",
    "summary": r"(?i)summary|profile|objective|about\s+me|overview",
    "achievements": r"(?i)achievements?|accomplishments?|awards?|honors?",
}

DATE_PATTERNS = [
    r"(?i)(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{4})",
    r"(\d{1,2})[/-](\d{4})",
    r"(\d{4})",
]


class ResumeParser:
    def __init__(self, spacy_model: str = "en_core_web_sm"):
        _try_import_spacy()
        _try_import_pdfplumber()
        _try_import_pymupdf()
        _try_import_sklearn()
        self.nlp = None
        if SPACY_AVAILABLE:
            try:
                import spacy
                self.nlp = spacy.load(spacy_model)
            except Exception:
                try:
                    import spacy
                    self.nlp = spacy.load("en_core_web_sm")
                except Exception:
                    logger.warning("spaCy model not available, using regex-only parsing")

    def extract_text_from_pdf(self, pdf_path: str) -> str:
        text = ""
        if PDFPLUMBER_AVAILABLE:
            try:
                import pdfplumber
                with pdfplumber.open(pdf_path) as pdf:
                    for page in pdf.pages:
                        extracted = page.extract_text()
                        if extracted:
                            text += extracted + "\n"
                return text.strip()
            except Exception as e:
                logger.warning(f"pdfplumber failed: {e}")

        if PYMUPDF_AVAILABLE:
            try:
                import fitz
                doc = fitz.open(pdf_path)
                for page in doc:
                    text += page.get_text() + "\n"
                return text.strip()
            except Exception as e:
                logger.warning(f"PyMuPDF failed: {e}")

        raise RuntimeError(f"No PDF parser available for {pdf_path}")

    def extract_text_from_file(self, file_path: str) -> str:
        path = Path(file_path)
        if path.suffix.lower() == ".pdf":
            return self.extract_text_from_pdf(file_path)
        elif path.suffix.lower() in [".txt", ".text"]:
            return path.read_text(encoding="utf-8", errors="ignore")
        elif path.suffix.lower() in [".doc", ".docx"]:
            try:
                import docx
                doc = docx.Document(file_path)
                return "\n".join([p.text for p in doc.paragraphs])
            except Exception:
                raise RuntimeError(f"Cannot read {path.suffix} file without python-docx")
        else:
            raise ValueError(f"Unsupported file type: {path.suffix}")

    def extract_contact_info(self, text: str) -> Dict:
        contact = {}

        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
        emails = re.findall(email_pattern, text)
        if emails:
            contact["email"] = emails[0]

        phone_patterns = [
            r"\+?1?\s*[-.]?\s*\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
            r"\+\d{1,3}[-.\s]?\d{10}",
            r"\d{10}",
        ]
        for pattern in phone_patterns:
            phones = re.findall(pattern, text)
            if phones:
                contact["phone"] = re.sub(r"\s+", "", phones[0])
                break

        linkedin_pattern = r"linkedin\.com/in/([A-Za-z0-9\-_]+)"
        linkedin = re.findall(linkedin_pattern, text, re.IGNORECASE)
        if linkedin:
            contact["linkedin_url"] = f"https://linkedin.com/in/{linkedin[0]}"

        github_pattern = r"github\.com/([A-Za-z0-9\-_]+)"
        github = re.findall(github_pattern, text, re.IGNORECASE)
        if github:
            contact["github_url"] = f"https://github.com/{github[0]}"

        portfolio_patterns = [
            r"(?:portfolio|website|site):\s*(https?://[^\s]+)",
            r"(https?://(?:www\.)?(?!linkedin|github)[A-Za-z0-9\-]+\.[a-z]{2,}(?:/[^\s]*)?)",
        ]
        for pattern in portfolio_patterns:
            portfolio = re.findall(pattern, text, re.IGNORECASE)
            if portfolio:
                contact["portfolio_url"] = portfolio[0] if isinstance(portfolio[0], str) else portfolio[0][0]
                break

        return contact

    def extract_name(self, text: str) -> str:
        if self.nlp:
            doc = self.nlp(text[:500])
            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    return ent.text.strip()

        lines = text.strip().split("\n")
        for line in lines[:5]:
            line = line.strip()
            if (
                2 <= len(line.split()) <= 4
                and not re.search(r"[@\d]", line)
                and not re.search(r"(?i)resume|curriculum|vitae|cv", line)
            ):
                return line

        return ""

    def extract_skills(self, text: str) -> List[Dict]:
        text_lower = text.lower()
        found_skills = []
        seen = set()

        for skill in ALL_SKILLS:
            canonical = SKILL_SYNONYMS.get(skill, skill)
            if canonical in seen:
                continue

            patterns = [
                r"\b" + re.escape(skill) + r"\b",
                r"\b" + re.escape(canonical) + r"\b",
            ]
            for pattern in patterns:
                if re.search(pattern, text_lower):
                    seen.add(canonical)
                    category = self._get_skill_category(canonical)
                    found_skills.append({
                        "skill_name": canonical.title() if len(canonical) > 3 else canonical.upper(),
                        "category": category,
                        "proficiency": "intermediate",
                        "years": 0.0,
                    })
                    break

        return found_skills

    def _get_skill_category(self, skill: str) -> str:
        skill_lower = skill.lower()
        for category, skills in SKILL_DICTIONARY.items():
            if skill_lower in [s.lower() for s in skills]:
                return category
        return "other"

    def extract_experience(self, text: str) -> List[Dict]:
        experiences = []
        sections = self._split_into_sections(text)
        exp_text = sections.get("experience", "")

        if not exp_text:
            return experiences

        entries = self._split_section_entries(exp_text)

        for entry in entries:
            if len(entry.strip()) < 20:
                continue

            exp = self._parse_experience_entry(entry)
            if exp and exp.get("company"):
                experiences.append(exp)

        return experiences

    def _parse_experience_entry(self, text: str) -> Dict:
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
        if not lines:
            return {}

        exp = {
            "company": "",
            "title": "",
            "location": "",
            "start_date": None,
            "end_date": None,
            "is_current": False,
            "description": "",
            "technologies": [],
            "duration_months": 0,
        }

        date_pattern = r"(?i)(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+(\d{4})"
        current_pattern = r"(?i)(present|current|now|ongoing)"

        header_text = " ".join(lines[:3])
        dates = re.findall(date_pattern, header_text)

        if dates:
            exp["start_date"] = f"{dates[0][0]} {dates[0][1]}"
            if len(dates) > 1:
                exp["end_date"] = f"{dates[1][0]} {dates[1][1]}"
            elif re.search(current_pattern, header_text):
                exp["is_current"] = True
                exp["end_date"] = "Present"

        for line in lines[:2]:
            if re.search(r"[A-Z][a-z]+\s+[A-Z]", line) or re.search(r"Inc\.|Ltd\.|LLC|Corp\.|Co\.", line):
                if not exp["company"]:
                    exp["company"] = line.strip()
            elif re.search(r"(?i)(engineer|developer|analyst|manager|designer|lead|architect|scientist|intern)", line):
                if not exp["title"]:
                    exp["title"] = line.strip()

        if not exp["company"] and lines:
            exp["company"] = lines[0]
        if not exp["title"] and len(lines) > 1:
            exp["title"] = lines[1]

        description_lines = []
        for line in lines[2:]:
            if line.startswith(("•", "-", "*", "·", "▪")):
                description_lines.append(line.lstrip("•-*·▪ ").strip())
            elif len(line) > 30:
                description_lines.append(line)
        exp["description"] = "\n".join(description_lines)

        exp["technologies"] = [
            s["skill_name"] for s in self.extract_skills(exp["description"])
        ]

        if exp.get("start_date") and exp.get("end_date") and exp["end_date"] != "Present":
            try:
                start = self._parse_date(exp["start_date"])
                end = self._parse_date(exp["end_date"])
                if start and end:
                    delta = (end - start).days // 30
                    exp["duration_months"] = max(0, delta)
            except Exception:
                pass

        return exp

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        months = {
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        if not date_str or date_str.lower() in ("present", "current", "now"):
            return datetime.utcnow()
        try:
            parts = date_str.lower().split()
            if len(parts) == 2:
                month = months.get(parts[0][:3], 1)
                year = int(parts[1])
                return datetime(year, month, 1)
            elif len(parts) == 1 and parts[0].isdigit():
                return datetime(int(parts[0]), 1, 1)
        except Exception:
            pass
        return None

    def extract_education(self, text: str) -> List[Dict]:
        education = []
        sections = self._split_into_sections(text)
        edu_text = sections.get("education", "")
        if not edu_text:
            return education

        degree_patterns = [
            r"(?i)(bachelor(?:'?s)?|b\.?s\.?|b\.?e\.?|b\.?tech\.?|b\.?sc\.?|b\.?a\.?)",
            r"(?i)(master(?:'?s)?|m\.?s\.?|m\.?e\.?|m\.?tech\.?|m\.?sc\.?|m\.?b\.?a\.?)",
            r"(?i)(ph\.?d\.?|doctor(?:ate)?)",
            r"(?i)(associate(?:'?s)?|a\.?s\.?|a\.?a\.?)",
            r"(?i)(diploma|certificate|certification)",
        ]

        entries = self._split_section_entries(edu_text)
        for entry in entries:
            if len(entry.strip()) < 10:
                continue
            lines = [l.strip() for l in entry.split("\n") if l.strip()]
            edu = {
                "institution": "",
                "degree": "",
                "field_of_study": "",
                "start_date": None,
                "end_date": None,
                "gpa": None,
                "description": "",
            }

            for line in lines:
                for pattern in degree_patterns:
                    if re.search(pattern, line):
                        edu["degree"] = line.strip()
                        field_match = re.search(r"(?:in|of)\s+([A-Za-z\s]+)", line, re.IGNORECASE)
                        if field_match:
                            edu["field_of_study"] = field_match.group(1).strip()
                        break

                if not edu["institution"]:
                    if re.search(r"(?i)(university|college|institute|school|academy)", line):
                        edu["institution"] = line.strip()

                gpa_match = re.search(r"(?i)(?:gpa|cgpa|grade)[:\s]+(\d+\.?\d*)", line)
                if gpa_match:
                    edu["gpa"] = float(gpa_match.group(1))

            if not edu["institution"] and lines:
                edu["institution"] = lines[0]

            if edu["institution"]:
                education.append(edu)

        return education

    def extract_projects(self, text: str) -> List[Dict]:
        projects = []
        sections = self._split_into_sections(text)
        proj_text = sections.get("projects", "")
        if not proj_text:
            return projects

        entries = self._split_section_entries(proj_text)
        for entry in entries:
            if len(entry.strip()) < 20:
                continue
            lines = [l.strip() for l in entry.split("\n") if l.strip()]
            proj = {
                "name": "",
                "description": "",
                "technologies": [],
                "url": "",
                "github_url": "",
                "highlights": [],
            }

            if lines:
                proj["name"] = lines[0].strip("•-*·▪ ").strip()

            desc_lines = []
            for line in lines[1:]:
                if line.startswith(("•", "-", "*", "·", "▪")):
                    proj["highlights"].append(line.lstrip("•-*·▪ ").strip())
                else:
                    desc_lines.append(line)
                github_match = re.search(r"github\.com/([^\s]+)", line, re.IGNORECASE)
                if github_match:
                    proj["github_url"] = f"https://github.com/{github_match.group(1)}"

            proj["description"] = " ".join(desc_lines)
            proj["technologies"] = [
                s["skill_name"] for s in self.extract_skills(entry)
            ]

            if proj["name"]:
                projects.append(proj)

        return projects

    def extract_certifications(self, text: str) -> List[Dict]:
        certs = []
        sections = self._split_into_sections(text)
        cert_text = sections.get("certifications", "")
        if not cert_text:
            return certs

        lines = [l.strip() for l in cert_text.split("\n") if l.strip()]
        for line in lines:
            line = line.lstrip("•-*·▪ ").strip()
            if len(line) < 5:
                continue
            cert = {"name": line, "issuer": "", "issue_date": None, "expiry_date": None}
            issuer_patterns = [
                r"(?:by|from|issued\s+by)\s+([A-Za-z\s]+)",
                r"[-–]\s*([A-Za-z\s]+)$",
            ]
            for pattern in issuer_patterns:
                m = re.search(pattern, line, re.IGNORECASE)
                if m:
                    cert["issuer"] = m.group(1).strip()
                    cert["name"] = line[: m.start()].strip().rstrip("-–").strip()
                    break
            certs.append(cert)

        return certs

    def extract_summary(self, text: str) -> str:
        sections = self._split_into_sections(text)
        return sections.get("summary", "").strip()

    def calculate_total_experience(self, experiences: List[Dict]) -> float:
        total_months = sum(exp.get("duration_months", 0) for exp in experiences)
        current_exp = [e for e in experiences if e.get("is_current")]
        for exp in current_exp:
            if exp.get("start_date"):
                start = self._parse_date(exp["start_date"])
                if start:
                    months = (datetime.utcnow() - start).days // 30
                    total_months += max(0, months)
        return round(total_months / 12, 1)

    def _split_into_sections(self, text: str) -> Dict[str, str]:
        sections = {}
        lines = text.split("\n")
        current_section = "header"
        current_lines = []
        section_order = []

        for line in lines:
            stripped = line.strip()
            matched_section = None
            for section_name, pattern in SECTION_PATTERNS.items():
                clean_pattern = pattern.replace("(?i)", "")
                full_pattern = r"^(?:" + clean_pattern + r")\s*:?\s*$"
                if re.match(full_pattern, stripped, re.IGNORECASE) and len(stripped) < 60:
                    matched_section = section_name
                    break

            if matched_section:
                if current_section and current_lines:
                    sections[current_section] = "\n".join(current_lines)
                current_section = matched_section
                current_lines = []
                section_order.append(matched_section)
            else:
                current_lines.append(line)

        if current_section and current_lines:
            sections[current_section] = "\n".join(current_lines)

        return sections

    def _split_section_entries(self, text: str) -> List[str]:
        entries = []
        current_entry = []
        lines = text.split("\n")

        for line in lines:
            stripped = line.strip()
            is_entry_start = (
                (stripped and stripped[0].isupper() and len(stripped.split()) <= 8)
                or re.match(r"^\d{4}\s*[-–]", stripped)
                or re.match(r"^[A-Z][A-Z\s&,]+\s*(?:\||\||-|–|at|@)", stripped)
            )
            if is_entry_start and current_entry and any(l.strip() for l in current_entry):
                entries.append("\n".join(current_entry))
                current_entry = [line]
            else:
                current_entry.append(line)

        if current_entry:
            entries.append("\n".join(current_entry))

        return [e for e in entries if e.strip()]

    def parse(self, file_path: str) -> Dict:
        text = self.extract_text_from_file(file_path)
        return self.parse_text(text)

    def parse_text(self, text: str) -> Dict:
        contact = self.extract_contact_info(text)
        name = self.extract_name(text)
        skills = self.extract_skills(text)
        experiences = self.extract_experience(text)
        education = self.extract_education(text)
        projects = self.extract_projects(text)
        certifications = self.extract_certifications(text)
        summary = self.extract_summary(text)
        total_experience = self.calculate_total_experience(experiences)

        return {
            "name": name,
            "email": contact.get("email", ""),
            "phone": contact.get("phone", ""),
            "linkedin_url": contact.get("linkedin_url", ""),
            "github_url": contact.get("github_url", ""),
            "portfolio_url": contact.get("portfolio_url", ""),
            "summary": summary,
            "years_of_experience": total_experience,
            "skills": skills,
            "experiences": experiences,
            "education": education,
            "projects": projects,
            "certifications": certifications,
            "raw_text": text,
        }
