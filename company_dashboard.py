import base64
from pathlib import Path
import json
from uuid import uuid4
import streamlit as st
from langgraph.types import Command
from world_agent import build_agent
from markets import MARKETS, flag
from city_views import show_views

from collections import Counter
from math import isfinite

def company_name(value):
    return " ".join((value or "").split())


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


def valid_pay(value):
    return type(value) in (int, float) and isfinite(value) and value > 0

st.set_page_config(page_title="Talent Market Scout", page_icon="🧭", layout="wide")


@st.cache_data
def banner():
    path = Path(__file__).with_name("skyline.png")
    if path.exists():
        return 'url("data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode() + '")'
    return 'linear-gradient(120deg,#24225c,#9263ce)'


st.markdown("""
<style>
.block-container{max-width:1120px;padding-top:4.3rem}
.scout{display:flex;align-items:center;gap:12px;margin-bottom:20px;font-size:21px;font-weight:750;letter-spacing:-.65px}
.mark{width:39px;height:39px;border-radius:13px;background:linear-gradient(145deg,#876aff,#4627b9);position:relative}
.mark:before{content:"";position:absolute;inset:7px;border:1.5px solid #fff9;border-radius:50%}
.mark:after{content:"";position:absolute;inset:6px 13px;background:linear-gradient(white 50%,#84f4d2 50%);clip-path:polygon(50% 0,100% 50%,50% 100%,0 50%);transform:rotate(40deg)}
.scout small{margin-left:auto;font-size:13px;letter-spacing:0;font-weight:500;opacity:.75}
.sky{padding:clamp(23px,4vw,44px);border-radius:22px;background:linear-gradient(90deg,#101339fa,#171643d9 40%,#16153405 95%),BANNER center 57%/cover;color:white;margin-bottom:6px}
.sky b{font-size:11px;letter-spacing:2px;color:#a0f6de}
.sky .headline{font-size:clamp(30px,4vw,46px);line-height:1.09;font-weight:750;letter-spacing:-1.6px;margin:13px 0}
.sky .detail{font-size:16px;max-width:395px;line-height:1.5;color:#eeeefa}
[data-testid="stForm"],[data-testid="stMetric"]{border-radius:18px;border:1px solid #8984bb3b;padding:clamp(16px,3vw,28px);box-shadow:0 6px 22px #19174508;background:var(--background-color)}
[data-testid="stFormSubmitButton"] button{background:#5939ce;color:white;border:0;border-radius:11px;padding:.7rem 1.6rem}
[data-testid="stFormSubmitButton"] button:hover{background:#4426ad;color:white}
@media(max-width:650px){.scout small{display:none}.sky{background-position:65% center;box-shadow:inset 0 0 0 500px #10133968}}
</style>
<div class="scout"><span class="mark"></span>Talent Market Scout<small>Adzuna listings &nbsp; / &nbsp; Gemini analysis</small></div>
<div class="sky"><b>HIRING RESEARCH</b><div class="headline" role="heading" aria-level="1">Explore your<br>talent market.</div>
<div class="detail">See who’s hiring, which skills appear most often and what employers disclose about pay.</div></div>
""".replace("BANNER", banner()), unsafe_allow_html=True)
state = st.session_state


from html import escape
import re

root = Path(__file__).resolve().parent
mode = st.radio("Source", ["Saved reports", "Live search", "Company research"], horizontal=True)
if mode == "Company research":
    from company_research import company_panel
    company_panel()
    st.stop()
reports = {}


def search_error(exc):
    # Never return server messages, URLs, user data or credentials to the page.
    chain=[]
    while exc is not None and len(chain)<6:
        chain.append(str(exc).lower())
        exc=exc.__cause__ or exc.__context__
    msg=" ".join(chain)
    rules=[
        (("reported as leaked","key was leaked"),"Gemini blocked a leaked key. Replace it in Secrets."),
        (("api_key_invalid","api key not valid","invalid api key","api key expired","api_key_expired"),"Gemini rejected the key. Check GOOGLE_API_KEY in Secrets."),
        (("api_key_service_blocked","permission_denied","requests from","api_key_ip","referer","service_disabled"),"Google access denied. Check project permissions and key restrictions."),
        (("resource_exhausted","quota exceeded","429 too many"),"Google quota or rate limit reached. Check project usage."),
        (("location is not supported","unsupported region"),"Google reports an unsupported server location."),
        (("model_not_found","is not found for api version","not supported for generatecontent"),"Check GEMINI_MODEL availability for this project."),
        (("response_schema","responseschema","response_json_schema","responsejsonschema","json schema","function_declarations","functiondeclarations","tool_config"),"Google rejected the response schema or tool configuration."),
        (("temperature","top_p","top_k"),"Google rejected a generation setting."),
        (("invalid_argument","invalid argument","invalid json payload"),"Google rejected a request parameter. Check model and structured output settings."),
    ]
    for markers,description in rules:
        if any(marker in msg for marker in markers):return description
    return "No specific reason identified."

def prepare_search():
    import os
    import tools
    from dotenv import dotenv_values
    local=dotenv_values(root/".env")
    absent=[]
    for k in ("GOOGLE_API_KEY","ADZUNA_APP_ID","ADZUNA_APP_KEY","GEMINI_MODEL"):
        raw=os.getenv(k) or local.get(k) or ""
        v=raw.strip()
        if not v and k=="GEMINI_MODEL":continue
        if not v or v.upper().startswith(("YOUR_","NEW_")) or any(ch.isspace() or ch in "'\"" for ch in v):
            absent.append(k)
            continue
        if raw!=v or not os.getenv(k):os.environ[k]=v
        if k.startswith("ADZUNA_") and isinstance(getattr(tools,"config",None),dict):
            tools.config[k]=v
    return absent

def execute(item, payload):
    missing=prepare_search()
    if missing:
        item["output"]={"errors":["Check Streamlit Secrets for missing or invalid values: "+", ".join(missing)]}
        return
    try:
        with st.spinner("Researching " + item["city"]):
            item["output"] = item["graph"].invoke(payload, item["cfg"])
    except Exception as exc:
        item["output"] = {"errors": ["Search failed (" + type(exc).__name__ + "). " + search_error(exc)]}


if mode == "Saved reports":
    st.caption("From your samples folder · No API requests")
    for file in sorted((root / "samples").glob("*.json")):
        try:
            from models import MarketReport
            report = MarketReport.model_validate_json(file.read_text(encoding="utf-8-sig")).model_dump()
            md = file.with_suffix(".md")
            reports[file.stem] = (report, md.read_text(encoding="utf-8-sig") if md.exists() else "", [])
        except (ValueError, OSError, TypeError):
            st.warning("Could not read " + file.name)
    if not reports:
        st.info("Place a report JSON in samples or choose Live search.")
else:
    places = {name: record[2].split("|") for name, record in MARKETS.items()}
    left, right = st.columns([3, 2])
    country = left.selectbox("Country", list(places), format_func=lambda name: flag(name) + "  " + name)
    code, currency, _ = MARKETS[country]
    right.markdown(f"""
    <div style="display:flex;align-items:center;gap:14px;margin-top:12px;padding:12px 18px;border:1px solid #9182ca55;border-radius:14px">
    <img referrerpolicy="no-referrer" src="https://flagcdn.com/w80/{code}.png" width="46" alt="{code.upper()}" style="border-radius:4px;box-shadow:0 0 0 1px #aaa4">
    <div><strong>{country}</strong><br><small>{code.upper()} &middot; {currency} &middot; Local currency</small></div></div>
    """, unsafe_allow_html=True)
    cities = st.multiselect("Cities or regions · select up to 3", places[country],
                            default=places[country][:1], max_selections=3,
                            accept_new_options=True, key=country)
    show_views(cities, country)
    with st.form("new"):
        role = st.text_input("Job title", "Data Analyst").strip()
        a, b = st.columns(2)
        level = a.selectbox("Experience", ["Any", "Fresher", "Junior", "Mid-level", "Senior"])
        work = b.selectbox("Work preference", ["Any", "Remote", "On-site"])
        st.caption(f"Up to {3*len(cities)} Adzuna calls plus Gemini requests. Each location runs separately.")
        start = st.form_submit_button("Start search", type="primary")
    if start and role and cities:
        state.runs = []
        for city in cities:
            q = {"role":role, "location":city + ", " + country}
            if level != "Any":
                q["seniority"] = level
            if work != "Any":
                q["remote"] = work == "Remote"
            item = dict(city=city, graph=build_agent(), cfg={"configurable":{"thread_id":str(uuid4())}})
            execute(item, q)
            state.runs.append(item)
    elif start:
        st.warning("Enter a title and select a location.")
    for item in state.get("runs", []):
        out = item["output"]
        city = item["city"]
        if out.get("__interrupt__"):
            with st.form(item["cfg"]["configurable"]["thread_id"]):
                st.subheader(city)
                answers = {q:st.text_input(q).strip() for q in out["__interrupt__"][0].value}
                if st.form_submit_button("Continue"):
                    if all(answers.values()):
                        execute(item, Command(resume=answers))
                        st.rerun()
                    else:
                        st.warning("Please answer all questions.")
        for err in out.get("errors", []):
            st.warning(city + " · " + err)
        if out.get("final_report"):
            reports[city] = (out["final_report"], out["markdown_report"], out["filtered_jobs"])

if not reports:
    st.stop()
if len(reports)>1:
    st.subheader("Compare samples")
    st.dataframe([{"Market":r["location"], "Role":r["role"], "Analyzed":r["total_jobs"],
                   "Pay disclosed (%)":r["salary_analysis"]["salary_disclosure_percentage"],
                   "Outlook":r["hiring_outlook"]} for r,_,_ in reports.values()], hide_index=True)
key = st.selectbox("Report", list(reports), format_func=lambda k: reports[k][0]["role"]+" · "+reports[k][0]["location"]+" / "+k)
r, md, jobs = reports[key]
r = dict(r, top_employers=merge_employers(r["top_employers"]))
pay = r["salary_analysis"]
st.subheader(r["role"] + " · " + r["location"])
a,b,c = st.columns(3)
a.metric("Jobs analyzed", r["total_jobs"])
b.metric("Pay disclosed", str(pay["salary_disclosure_percentage"])+"%")
c.metric("Hiring outlook", r["hiring_outlook"])
st.write(r["summary"])
a,b = st.columns(2)
with a:
    st.subheader("Skills in postings")
    for skill in r["top_skills"]:
        st.progress(float(skill["percentage"])/100, text=f"{skill['skill']} · {skill['count']} jobs ({skill['percentage']}%)")
    if not r["top_skills"]:
        st.caption("No tracked skills detected.")
with b:
    st.subheader("Top employers")
    for org in r["top_employers"]:
        name=escape(org["company"])
        st.markdown(f'<div style="padding:8px 0;border-bottom:1px solid #8883"><b style="float:right">{org["job_count"]}</b><b style="background:#e8e4ff;color:#4834ad;padding:5px;border-radius:7px">{escape(org["company"][:2].upper())}</b> &nbsp;{name}</div>', unsafe_allow_html=True)
st.subheader("Salary · " + pay["currency"] + " / " + pay["period"])
n = pay.get("sample_size") or 0
middle = pay.get("median_salary")
if n < 1 or not valid_pay(middle):
    st.info("No usable salary ranges in this sample.")
elif n == 1:
    st.metric("Reported range midpoint", f"{pay['currency']} {middle:,.2f}")
    st.caption("Only one usable salary range. This midpoint cannot establish market pay.")
else:
    measures = [("25th percentile", "lower_quartile"), ("Median", "median_salary"),
                ("75th percentile", "upper_quartile")]
    rows = [{"Measure": label, "Pay": pay[k]} for label, k in measures if valid_pay(pay.get(k))]
    st.vega_lite_chart(spec={
        "data": {"values": rows},
        "mark": {"type": "bar", "color": "#7756DF"},
        "encoding": {
            "x": {"field": "Measure", "type": "nominal", "sort": None, "title": None,
                  "axis": {"labelAngle": 0}},
            "y": {"field": "Pay", "type": "quantitative", "title": pay["currency"],
                  "scale": {"zero": True, "domainMin": 0}},
            "tooltip": [{"field": "Measure", "type": "nominal"},
                        {"field": "Pay", "type": "quantitative", "format": ",.2f"}]
        }
    }, use_container_width=True)
    st.caption(f"Based on {n} salary ranges.")
md = md.replace("â€”","—").replace("Â·","·")
with st.expander("Full report and run notes"):
    if md:
        st.markdown(md)
    else:
        st.json(r)
if jobs:
    st.subheader("Matching listings")
    st.dataframe([{k:j.get(k) for k in ("title","company","location","created","url")} for j in jobs],
                 column_config={"url":st.column_config.LinkColumn("Listing",display_text="View job")}, hide_index=True)
slug=re.sub("[^a-z0-9]+","_", (r["role"]+" "+r["location"]).lower())
a,b=st.columns(2)
a.download_button("Download JSON",json.dumps(r,indent=2,ensure_ascii=False),slug+".json","application/json")
if md:
    b.download_button("Download Markdown",md,slug+".md","text/markdown")
