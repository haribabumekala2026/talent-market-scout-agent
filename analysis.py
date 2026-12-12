import re
from collections import Counter
from statistics import median, quantiles
from datetime import datetime, timezone


SKILLS = {
    "Python": ["python"],
    "Java": ["java"],
    "SQL": ["sql", "mysql", "postgresql"],
    "JavaScript": ["javascript", "js"],
    "React": ["react", "reactjs"],
    "Django": ["django"],
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Git": ["git", "github"],
    "Excel": ["excel"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Machine Learning": ["machine learning"],
    "Deep Learning": ["deep learning"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "MongoDB": ["mongodb"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "Generative AI": ["generative ai", "genai"],
    "Communication": ["communication"],
    "Data Analysis": ["data analysis"]
}


def remove_duplicates(jobs):
    unique_jobs = []
    seen = set()

    for job in jobs:
        job_id = job.get("id")

        if job_id:
            key = ("id", str(job_id))
        else:
            key = (
                "details",
                (job.get("title") or "").lower().strip(),
                (job.get("company") or "").lower().strip(),
                (job.get("location") or "").lower().strip()
            )

        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)

    return unique_jobs


def analyze_skills(jobs):
    skill_counts = Counter()

    for job in jobs:
        description = (
            job.get("description") or ""
        ).lower()

        title = (job.get("title") or "").lower()

        text = title + " " + description

        for skill, keywords in SKILLS.items():
            for keyword in keywords:
                pattern = (
                    r"(?<!\w)"
                    + re.escape(keyword)
                    + r"(?!\w)"
                )

                if re.search(pattern, text):
                    skill_counts[skill] += 1
                    break

    total_jobs = len(jobs)
    results = []

    for skill, count in skill_counts.most_common(15):
        percentage = round(
            (count / total_jobs) * 100, 2
        ) if total_jobs else 0

        results.append({
            "skill": skill,
            "count": count,
            "percentage": percentage
        })

    return results


def analyze_employers(jobs):
    companies = Counter()

    for job in jobs:
        company = (job.get("company") or "").strip()

        if company:
            companies[company] += 1

    return [
        {
            "company": company,
            "job_count": count
        }
        for company, count in companies.most_common(10)
    ]


def analyze_salary(jobs, currency="INR", period="Annual"):
    salaries = []
    disclosed = 0

    for job in jobs:
        predicted = str(
            job.get("salary_is_predicted", "")
        ).lower()

        if predicted not in ("0", "false"):
            continue

        if job.get("currency", currency) != currency:
            continue

        if job.get("period", period) != period:
            continue

        low = job.get("salary_min")
        high = job.get("salary_max")

        valid_low = isinstance(low, (int, float)) and low > 0
        valid_high = isinstance(high, (int, float)) and high > 0

        if valid_low or valid_high:
            disclosed += 1

        if valid_low and valid_high and low <= high:
            salaries.append((low + high) / 2)

    disclosure = round(
        (disclosed / len(jobs)) * 100, 2
    ) if jobs else 0

    lower = None
    upper = None
    middle = None

    if salaries:
        middle = round(median(salaries), 2)

    if len(salaries) >= 2:
        quartiles = quantiles(
            salaries,
            n=4,
            method="inclusive"
        )

        lower = round(quartiles[0], 2)
        upper = round(quartiles[2], 2)

    return {
        "currency": currency,
        "period": period,
        "median_salary": middle,
        "lower_quartile": lower,
        "upper_quartile": upper,
        "salary_disclosure_percentage": disclosure,
        "sample_size": len(salaries)
    }


def analyze_recency(jobs):
    now = datetime.now(timezone.utc)

    last_7_days = 0
    last_30_days = 0
    unknown_dates = 0

    for job in jobs:
        created = job.get("created")

        if not created:
            unknown_dates += 1
            continue

        try:
            date = datetime.fromisoformat(
                created.replace("Z", "+00:00")
            )

            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)

            age = (now - date).total_seconds() / 86400

            if 0 <= age <= 7:
                last_7_days += 1

            if 0 <= age <= 30:
                last_30_days += 1

        except (ValueError, TypeError, AttributeError):
            unknown_dates += 1

    return {
        "last_7_days": last_7_days,
        "last_30_days": last_30_days,
        "unknown_dates": unknown_dates
    }


def analyze_jobs(jobs, currency="INR", period="Annual"):
    unique_jobs = remove_duplicates(jobs)

    return {
        "total_jobs": len(unique_jobs),
        "duplicates_removed": len(jobs) - len(unique_jobs),
        "top_skills": analyze_skills(unique_jobs),
        "top_employers": analyze_employers(unique_jobs),
        "salary_analysis": analyze_salary(
            unique_jobs,
            currency,
            period
        ),
        "recency": analyze_recency(unique_jobs)
    }