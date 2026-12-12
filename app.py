import json
from uuid import uuid4
import streamlit as st
from langgraph.types import Command
from agent import build_agent

st.set_page_config(page_title="Talent Market Scout", layout="wide")
st.title("Talent Market Scout")
st.caption("Search Adzuna listings and review a Gemini-assisted market report.")
state = st.session_state


def run(payload):
    try:
        with st.spinner("Checking your request and preparing resultsâ€¦"):
            result = state.graph.invoke(payload, state.config)
        state.result = result
    except Exception as exc:
        state.result = {"errors": [f"Run failed ({type(exc).__name__}). Check model access, API limits and network."]}


with st.form("search"):
    a, b = st.columns(2)
    role = a.text_input("Job title", "Data Analyst")
    location = b.text_input("Location", "Bangalore, India")
    level = a.text_input("Seniority (optional)")
    work = b.selectbox("Work preference", ["Any", "Remote", "On-site"])
    st.caption("Each search may use up to 3 Adzuna calls and multiple Gemini requests.")
    start = st.form_submit_button("Start search", type="primary")

if start:
    if not role.strip() or not location.strip():
        st.warning("Enter both a job title and a location.")
        st.stop()
    state.graph = build_agent()
    state.config = {"configurable": {"thread_id": str(uuid4())}}
    query = dict(role=role.strip(), location=location.strip())
    if level.strip():
        query["seniority"] = level.strip()
    if work != "Any":
        query["remote"] = work == "Remote"
    state.query = query
    run(query)

if "result" not in state:
    st.info("Start a search to see results here.")
    st.stop()

st.subheader(f"{state.query['role']} Â· {state.query['location']}")
pending = state.result.get("__interrupt__")
if pending:
    st.write("Please clarify your search")
    with st.form("answers_" + state.config["configurable"]["thread_id"]):
        answers = {q: st.text_input(q, key=f"{state.config['configurable']['thread_id']}_{i}").strip()
                   for i, q in enumerate(pending[0].value)}
        resume = st.form_submit_button("Continue")
    if resume and all(answers.values()):
        run(Command(resume=answers))
        st.rerun()
    if resume:
        st.warning("Answer each question before continuing.")
    st.stop()

result = state.result
for error in result.get("errors", []):
    st.warning(error)
if not result.get("final_report"):
    st.stop()

stats = result["analysis"]
a, b, c = st.columns(3)
a.metric("Jobs analyzed", stats["total_jobs"])
b.metric("Posted in last 7 days", stats["recency"]["last_7_days"])
c.metric("Salary disclosed", f"{stats['salary_analysis']['salary_disclosure_percentage']}%")
one, two = st.columns(2)
one.download_button("Download JSON", json.dumps(result["final_report"], indent=2, ensure_ascii=False),
                    "market_report.json", "application/json")
two.download_button("Download Markdown", result["markdown_report"], "market_report.md", "text/markdown")
st.markdown(result["markdown_report"])
with st.expander("Matching job listings"):
    st.dataframe([{k: j.get(k) for k in ("title", "company", "location", "created", "url")}
                  for j in result["filtered_jobs"]], hide_index=True)