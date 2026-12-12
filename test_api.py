import requests
from dotenv import dotenv_values

config = dotenv_values(".env")

# Gemini API Test
try:
    response = requests.get(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers={"x-goog-api-key": config["GOOGLE_API_KEY"]},
        timeout=20
    )

    if response.status_code == 200:
        print("Gemini API Connected Successfully")
    else:
        print("Gemini Error:", response.status_code)

except Exception as e:
    print("Gemini Error:", type(e)._name_)


# Adzuna API Test
try:
    url = "https://api.adzuna.com/v1/api/jobs/in/search/1"

    params = {
        "app_id": config["ADZUNA_APP_ID"],
        "app_key": config["ADZUNA_APP_KEY"],
        "what": "Python Developer",
        "where": "Bangalore",
        "results_per_page": 5
    }

    response = requests.get(
        url, params=params, timeout=20
    )

    if response.status_code == 200:
        data = response.json()
        print("Adzuna API Connected Successfully")
        print("Total Jobs:", data.get("count", 0))

        for job in data.get("results", []):
            print(job.get("title"))
    else:
        print("Adzuna Error:", response.status_code)

except Exception as e:
    print("Adzuna Error:", type(e)._name_)