# Talent Market Scout

Explore a hiring market by role and location, then compare employers using public company records. The Streamlit dashboard separates job-listing evidence from company-wide financial data.

**Try it without API keys.** Start the dashboard and choose **Saved reports** to open the Bangalore Data Analyst sample. For an offline company example, choose **Company research**, enter **Infosys**, leave the comparison field empty and select **Research company**.

## Run locally on Windows

Use Python 3.12 and PowerShell in the project directory. For a new checkout, run the following commands. Skip the first command if the project already has a working virtual environment.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m pip install reportlab
.\venv\Scripts\python.exe -m streamlit run company_dashboard.py
```

Open the Local URL printed in the terminal. Keep that terminal running. Press Ctrl+C to stop the server.

## Configure live job search

Create a local `.env` file beside `tools.py`. If one already exists, keep it and check the variable names. Get credentials from [Adzuna](https://developer.adzuna.com/) and [Google AI Studio](https://aistudio.google.com/).

```dotenv
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
GOOGLE_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
```

Use a Gemini model available to your project with tool calling and structured output. Never commit credentials, the virtual environment or Python cache files. Review exported reports before sharing.

## Dashboard guide

| Mode | How to use it | Output |
| --- | --- | --- |
| Saved reports | Place exported market report JSON files in `samples/` and select a report. | Review findings without a new search. |
| Live search | Choose one country, up to three cities, a role and optional preferences. Answer clarification questions if prompted. | Compare samples, inspect matching listings and download JSON or Markdown. |
| Company research | Enter one or two employers and confirm the matching Wikidata entities. | Compare revenue, net profit or loss and headcount. Download a PDF with sources. |

**Example comparison.** Enter Infosys and Microsoft, select 2022–2026 and confirm Microsoft Corporation (Q2283). The role and office location refine external research links. The figures describe global operations.

## How the application works

```mermaid
flowchart TD
    UI[Streamlit dashboard] --> Saved[Saved JSON reports]
    UI --> Intake[LangGraph intake]
    Intake --> Decision{Clarification needed?}
    Decision -->|Yes| Ask[Pause for user input]
    Ask -->|Resume| Plan[Build search plan]
    Decision -->|No| Plan
    Plan --> Search[Adzuna search tool]
    Search --> Filter[Deduplicate and filter listings]
    Filter -->|More evidence needed and calls remain| Search
    Filter --> Analyze[Compute sample statistics]
    Analyze --> Report[Gemini narrative and validated market report]
    Report --> Export[JSON and Markdown]
    UI --> Company[Company research]
    Company --> Sources[Infosys snapshot or Wikidata]
    Sources --> Compare[Company charts and PDF]
```

- `company_dashboard.py` routes the three modes and keeps each city run separate.
- `world_agent.py` coordinates the LangGraph workflow, clarification and tool calls. Checkpoints are in memory. Restarting the server clears pending runs.
- `tools.py` queries Adzuna. `analysis.py` handles duplicates and statistics. `models.py`, `state.py` and `prompts.py` define the data contracts and model instructions.
- `markets.py` maps countries to currencies. `city_views.py` provides optional landmark previews.
- `company_research.py` combines public company records, charts and ReportLab PDF exports independently of Gemini.

## Reading the results

Each location can use up to three Adzuna searches and multiple Gemini requests. Each search requests the first page of up to 50 listings. Three selected cities can use up to nine Adzuna calls. Review the sample size, salary coverage and run notes before interpreting results.

The Bangalore Data Analyst example contains nine matching listings with no disclosed salary ranges. This sample cannot support a salary estimate. Skill counts use a fixed keyword list and may miss synonyms.

Company research includes an offline Infosys snapshot for fiscal years ending March 2022–2026. Other company records come from [Wikidata](https://www.wikidata.org/) and may be incomplete. Verify material figures against the linked filings. Fiscal periods can differ across companies.

- Missing figures are left blank or shown with a dash. Employee growth requires consecutive years. A headcount decrease alone cannot establish layoffs.
- INR conversion applies one manually entered exchange rate across the selected years. This is a comparison scenario, not a historical exchange-rate series.
- Funding, project budgets, hiring breakdowns, layoffs and office policies may require separate research. The search buttons open external searches.
- Live searches send query details to external services and listing excerpts to Gemini. Wikidata lookups send company names. Avoid sensitive inputs.

## Quick checks

1. Load the saved sample and check the job count and salary coverage.
2. Search for a broad role such as Engineer in Texas. If asked, answer the clarification questions and confirm the run resumes.
3. Export a market report, place its JSON in `samples/` and reopen it from Saved reports.
4. Compare Infosys and Microsoft. Confirm both profiles before exporting. For a five-year comparison, check that each company has a PDF page.
5. Test INR conversion with a hypothetical rate of 85. Infosys FY2026 revenue should display as INR 171,343.00 cr. Switch back to USD to see USD 20.16B.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| HTTP 429 during live search | Review the provider's quota and retry guidance. Use saved reports while waiting. |
| No company profile | Confirm the entity in the dropdown. If Wikidata is unavailable, use the offline Infosys report. |
| No PDF button | Install ReportLab in the same environment that runs Streamlit and restart. |
| Empty saved report list | Check that the project contains a valid exported market report JSON in `samples/`. |
