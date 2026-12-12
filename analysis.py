import re
from collections import Counter
from statistics import median, quantiles
from datetime import datetime, timezone
from math import isfinite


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


def company_name(value):
    return " ".join((value or "").split())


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
                company_name(job.get("company")).casefold(),
                (job.get("location") or "").lower().strip()
            )
        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)
    return unique_jobs


def analyze_skills(jobs):
    skill_counts = Counter()
    for job in jobs:
        description = (job.get("description") or "").lower()
        title = (job.get("title") or "").lower()
        text = title + " " + description
        for skill, keywords in SKILLS.items():
            for keyword in keywords:
                pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
                if re.search(pattern, text):
                    skill_counts[skill] += 1
                    break
    return [
        {"skill": skill, "count": count, "percentage": round(count / len(jobs) * 100, 2)}
        for skill, count in skill_counts.most_common(15)
    ]


def merge_employers(rows):
    """Combine spelling variants before ranking, preserving the first display name."""
    counts = Counter()
    labels = {}
    for row in rows:
        name = company_name(row.get("company"))
        if name:
            key = name.casefold()
            labels.setdefault(key, name)
            counts[key] += row["job_count"]
    return [
        {"company": labels[key], "job_count": count}
        for key, count in counts.most_common(10)
    ]


def analyze_employers(jobs):
    return merge_employers({"company": j.get("company"), "job_count": 1} for j in jobs)


def valid_pay(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def analyze_salary(jobs, currency="INR", period="Annual"):
    salaries = []
    disclosed = 0
    for job in jobs:
        predicted = str(job.get("salary_is_predicted", "")).lower()
        if predicted not in ("0", "false"):
            continue
        if job.get("currency", currency) != currency or job.get("period", period) != period:
            continue
        low = job.get("salary_min")
        high = job.get("salary_max")
        valid_low = valid_pay(low)
        valid_high = valid_pay(high)
        if valid_low or valid_high:
            disclosed += 1
        if valid_low and valid_high and low <= high:
            salaries.append(low + (high - low) / 2)

    lower = upper = None
    middle = round(median(salaries), 2) if salaries else None
    if len(salaries) >= 2:
        quartiles = quantiles(salaries, n=4, method="inclusive")
        lower = round(quartiles[0], 2)
        upper = round(quartiles[2], 2)
    return {
        "currency": currency,
        "period": period,
        "median_salary": middle,
        "lower_quartile": lower,
        "upper_quartile": upper,
        "salary_disclosure_percentage": round(disclosed / len(jobs) * 100, 2) if jobs else 0,
        "sample_size": len(salaries)
    }


def analyze_recency(jobs):
    now = datetime.now(timezone.utc)
    last_7_days = last_30_days = unknown_dates = 0
    for job in jobs:
        created = job.get("created")
        if not created:
            unknown_dates += 1
            continue
        try:
            date = datetime.fromisoformat(created.replace("Z", "+00:00"))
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
        "salary_analysis": analyze_salary(unique_jobs, currency, period),
        "recency": analyze_recency(unique_jobs)
    }
