"""Run from the project folder. Importing this module makes no API calls."""
import json
import os
from uuid import uuid4
from datetime import datetime, timezone
from dotenv import dotenv_values
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command
from pydantic import BaseModel
from state import AgentState
from tools import search_jobs
from analysis import analyze_jobs, remove_duplicates
from models import SearchPlan, MarketReport, MarketInsight, Recommendation
from typing import Literal
import prompts as p
from markets import lock_market, CURRENCIES


class Narrative(BaseModel):
    summary: str
    market_insights: list[MarketInsight]
    recommendation: Recommendation
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str


class Questions(BaseModel):
    needs_clarification: bool
    questions: list[str]
    assumptions: list[str]


class Selection(BaseModel):
    relevant_ids: list[str]


def model():
    env = dotenv_values(".env")
    key = os.getenv("GOOGLE_API_KEY") or env.get("GOOGLE_API_KEY")
    if not key:
        raise ValueError("Missing GOOGLE_API_KEY")
    return ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL") or env.get("GEMINI_MODEL") or "gemini-3.5-flash-lite",
        google_api_key=key
    )


def ask(schema, instruction, payload):
    messages = [("system", instruction), ("human", json.dumps(payload, default=str))]
    result = model().with_structured_output(schema).invoke(messages)
    return schema.model_validate(result)


def intake(s):
    q = ask(Questions, p.CLARIFICATION_PROMPT, s)
    return {"clarification_questions": q.questions[:3] if q.needs_clarification else [],
            "assumptions": q.assumptions, "errors": [], "retry_count": 0,
            "jobs": [], "filtered_jobs": []}


def clarify(s):
    answers = interrupt(s["clarification_questions"])
    return {"clarification_answers": answers}


def plan(s):
    result = ask(SearchPlan, p.SEARCH_PLAN_PROMPT, s)
    return {"search_plan": lock_market(result.model_dump(), s["location"])}


def recent(job, days):
    try:
        stamp = datetime.fromisoformat(job["created"].replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - stamp).total_seconds()
        return 0 <= age <= days * 86400
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def collect(s):
    plan = s["search_plan"]
    errors = list(s["errors"])
    used = []
    jobs = []
    kept = []
    for attempt in range(3):
        request = {"plan": plan, "already_searched": used,
                   "relevant_count": len(kept), "remaining_calls": 3 - attempt}
        msg = model().bind_tools([search_jobs]).invoke([
            ("system", p.JOB_SEARCH_PROMPT + " Choose one unused title per call."),
            ("human", json.dumps(request))
        ])
        if not msg.tool_calls:
            errors.append("Model selected no further search.")
            break
        call = msg.tool_calls[0]
        title = str(call["args"].get("role", "")).strip()
        if call["name"] != "search_jobs" or not title or title.lower() in used:
            errors.append("Invalid or repeated search skipped.")
            break
        used.append(title.lower())
        result = search_jobs.invoke(dict(role=title, location=plan["location"],
                                         country=plan["country"], results_per_page=50))
        if result.get("error"):
            errors.append(result["error"])
            break
        old_count = len(jobs)
        jobs = remove_duplicates(jobs + result["jobs"])
        fresh = [j for j in jobs[old_count:] if recent(j, plan["days_back"])]
        for start in range(0, len(fresh), 20):
            batch = fresh[start:start + 20]
            rows = [{"id": str(i), "title": j["title"], "location": j["location"],
                     "description": (j.get("description") or "")[:1200]}
                    for i, j in enumerate(batch)]
            choice = ask(Selection, p.JOB_FILTER_PROMPT + " Return only relevant_ids.",
                         {"plan": plan, "preferences": {k: s.get(k) for k in
                          ("remote", "seniority", "clarification_answers")}, "jobs": rows})
            kept.extend(j for i, j in enumerate(batch) if str(i) in choice.relevant_ids)
        if len(kept) >= min(10, plan["target_jobs"]):
            break
    if len(kept) < plan["target_jobs"]:
        errors.append("Below target sample size. Only the first page per search was used.")
    if not kept:
        errors.append("No relevant dated jobs. No market conclusions generated.")
    return {"jobs": jobs, "filtered_jobs": kept, "errors": errors,
            "retry_count": max(0, len(used) - 1)}


def report(s):
    plan = s["search_plan"]
    currency = CURRENCIES.get(plan["country"].lower())
    notes = list(s["errors"])
    jobs = s["filtered_jobs"]
    if not currency or (s.get("currency") and s["currency"].upper() != currency):
        jobs = [dict(j, salary_is_predicted=True) for j in jobs]
        notes.append("Currency unavailable or mismatched. No conversion performed.")
    else:
        notes.append("Annual pay and local currency assumed from search country.")
    stats = analyze_jobs(jobs, currency=currency or "Unknown", period="Annual")
    notes.append("Skill counts use a fixed keyword list. Counts describe the sample.")
    run = dict(clarification_questions=s["clarification_questions"],
               clarification_answers=s.get("clarification_answers", {}),
               assumptions=s["assumptions"], jobs_analyzed=len(jobs), limitations=notes)
    data = ask(Narrative, p.ANALYSIS_PROMPT + p.REPORT_PROMPT + "\nReturn only Narrative fields. Other fields are filled by Python.",
               dict(plan=plan, statistics=stats, run_notes=run)).model_dump()
    for field in ("total_jobs", "top_employers", "top_skills", "salary_analysis"):
        data[field] = stats[field]
    data.update(role=plan["role"], location=plan["location"], run_notes=run)
    pay = stats["salary_analysis"]
    rec = data["recommendation"]
    rec.update(salary_min=pay["lower_quartile"], salary_max=pay["upper_quartile"])
    final = MarketReport.model_validate(data)
    lines = [f"# {final.role} — {final.location}", final.summary,
             f"Jobs analyzed: {len(jobs)} | Last 7 days: {stats['recency']['last_7_days']}",
             "## Employers", *[f"- {e.company}: {e.job_count}" for e in final.top_employers],
             "## Skills", *[f"- {k.skill}: {k.count} ({k.percentage}%)" for k in final.top_skills],
             "## Salary", f"Disclosure: {pay['salary_disclosure_percentage']}%",
             f"Annual median: {currency} {pay['median_salary']}" if pay["sample_size"] else "Median unavailable.",
             "## Insights", *[f"- {i.insight} ({i.evidence_count}) — {i.evidence}. {i.confidence}: {i.confidence_reason}" for i in final.market_insights],
             "## Recommendation", rec["recommended_job_title"], ", ".join(rec["required_skills"]),
             f"Middle 50%: {currency} {rec['salary_min']} to {rec['salary_max']}" if rec["salary_min"] is not None else "Band unavailable.",
             rec["reason"], f"## {final.hiring_outlook}", final.outlook_reason,
             "## Run notes", *[f"- {q}: {a}" for q,a in run["clarification_answers"].items()],
             *["- " + x for x in run["assumptions"] + notes]]
    return {"analysis": stats, "final_report": final.model_dump(),
            "markdown_report": "\n\n".join(lines)}


def build_agent():
    graph = StateGraph(AgentState)
    for node in (intake, clarify, plan, collect, report):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", lambda s: "clarify" if s["clarification_questions"] else "plan")
    graph.add_edge("clarify", "plan")
    graph.add_edge("plan", "collect")
    graph.add_conditional_edges("collect", lambda s: "report" if s["filtered_jobs"] else END)
    graph.add_edge("report", END)
    return graph.compile(checkpointer=MemorySaver())


agent = build_agent()

if __name__ == "__main__":
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    try:
        result = agent.invoke({"role": input("Role: "), "location": input("Location: ")}, cfg)
        if result.get("__interrupt__"):
            questions = result["__interrupt__"][0].value
            answers = {q: input(q + " ") for q in questions}
            result = agent.invoke(Command(resume=answers), cfg)
        print(result.get("markdown_report") or result.get("errors"))
    except Exception as exc:
        print("Run failed:", type(exc).__name__, "Check configuration and API limits.")
