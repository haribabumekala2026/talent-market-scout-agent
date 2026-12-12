from pathlib import Path

import requests
from dotenv import dotenv_values
from langchain_core.tools import tool


config = dotenv_values(Path(__file__).with_name(".env"))


@tool
def search_jobs(
    role: str,
    location: str,
    country: str = "in",
    results_per_page: int = 20
) -> dict:
    """Search live job listings using the Adzuna API."""

    app_id = config.get("ADZUNA_APP_ID")
    app_key = config.get("ADZUNA_APP_KEY")

    if not app_id or not app_key:
        return {
            "error": "Adzuna credentials missing",
            "jobs": []
        }

    country = country.lower().strip()

    if len(country) != 2 or not country.isalpha():
        return {
            "error": "Invalid country code",
            "jobs": []
        }

    url = (
        f"https://api.adzuna.com/v1/api/jobs/"
        f"{country}/search/1"
    )

    params = {
        "app_id": app_id,
        "app_key": app_key,
        "what": role,
        "where": location,
        "results_per_page": max(
            1, min(results_per_page, 50)
        )
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=20
        )

        if response.status_code != 200:
            return {
                "error": f"Adzuna HTTP {response.status_code}",
                "jobs": []
            }

        data = response.json()
        jobs = []

        for job in data.get("results", []):
            jobs.append({
                "id": job.get("id"),
                "title": job.get("title"),
                "company": (
                    job.get("company") or {}
                ).get("display_name"),
                "location": (
                    job.get("location") or {}
                ).get("display_name"),
                "description": job.get("description", ""),
                "salary_min": job.get("salary_min"),
                "salary_max": job.get("salary_max"),
                "salary_is_predicted": job.get(
                    "salary_is_predicted"
                ),
                "created": job.get("created"),
                "url": job.get("redirect_url")
            })

        return {
            "total_jobs": data.get("count", 0),
            "jobs": jobs
        }

    except ValueError:
        return {
            "error": "Invalid API response",
            "jobs": []
        }

    except requests.RequestException as e:
        return {
            "error": type(e).__name__,
            "jobs": []
        }