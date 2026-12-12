"""Company panel for Scout. No Gemini, Adzuna or API key required."""
from datetime import date
from urllib.parse import quote, urlencode
import re
import requests
import streamlit as st

BASE="https://www.infosys.com/"
FIN=BASE+"investors/reports-filings/financials/"
SOURCES={
"Company history":BASE+"about/history.html",
"FY22–23 financials (Form 20-F)":BASE+"investors/documents/form-20f-press-release-25jun2024.pdf#page=162",
"FY22–23 workforce":BASE+"investors/reports-filings/annual-report/annual/documents/infosys-ar-23.pdf#page=154",
"FY24–26 financials":FIN+"financials-ifrs.html",
"FY24–26 workforce":FIN+"employee-data.html",
"FY26 hiring":BASE+"about/esg/social/building-retaining-talent.html",
"Careers":BASE+"careers/"}
DATA={2022:(16311,2968,314015),2023:(18212,2983,343234),
      2024:(18562,3169,317240),2025:(19277,3162,323578),2026:(20158,3316,328594)}
def annual(lo,hi):
    return [{"FY ending March":str(y),"Revenue ($M)":r,"Net profit ($M)":p,"Employees":n}
            for y,(r,p,n) in DATA.items() if lo<=y<=hi]

@st.cache_data(ttl=21600,show_spinner=False)
def api(**params):
    r=requests.get("https://www.wikidata.org/w/api.php",params=dict(format="json",**params),
                   headers={"User-Agent":"TalentMarketScout/1.0 (Streamlit company lookup; Python requests)"},timeout=(4,10))
    r.raise_for_status()
    obj=r.json()
    if "error" in obj: raise ValueError("API error")
    return obj

def claims(entity,p):
    for c in entity.get("claims",{}).get(p,[]):
        v=c.get("mainsnak",{}).get("datavalue",{}).get("value")
        if v is None or c.get("rank")=="deprecated": continue
        t=(c.get("qualifiers",{}).get("P585") or [{}])[0].get("datavalue",{}).get("value",{}).get("time","")
        yield v,t.lstrip("+").split("-")[0]

def profile(qid,lo,hi):
    e=api(action="wbgetentities",ids=qid,props="claims")["entities"][qid]
    if "missing" in e: raise ValueError()
    ids=set()
    people={}
    for p,title in [("P112","Founders"),("P159","Headquarters")]:
        people[title]=[v["id"] for v,_ in claims(e,p)][:40]
        ids.update(people[title])
    rows=[]
    for p,title in [("P1128","Employees"),("P2139","Revenue"),("P2295","Net profit / loss")]:
        for v,year in claims(e,p):
            if year and not lo<=int(year)<=hi: continue
            unit=v.get("unit","1").split("/")[-1]
            if re.fullmatch("Q[0-9]+",unit): ids.add(unit)
            rows.append((year or "Undated",title,v["amount"].lstrip("+"),unit))
    labels={}
    keys=sorted(ids)
    for i in range(0,len(keys),50):
        items=api(action="wbgetentities",ids="|".join(keys[i:i+50]),props="labels",languages="en")["entities"]
        labels.update({k:v.get("labels",{}).get("en",{}).get("value",k) for k,v in items.items()})
    details={k:", ".join(labels.get(i,i) for i in vals) or "Unavailable" for k,vals in people.items()}
    details["Founded"]=", ".join(v["time"].lstrip("+").split("-")[0] for v,_ in claims(e,"P571")) or "Unavailable"
    table=[{"Year":y,"Metric":m,"Reported value":a,"Unit":{"Q4917":"USD","Q80524":"INR"}.get(u,labels.get(u,u)) if u!="1" else ("people" if m=="Employees" else "unknown")} for y,m,a,u in sorted(rows,reverse=True)]
    logo=next((v for v,_ in claims(e,"P154")),None)
    return details,table,logo

from collections import defaultdict

from io import BytesIO
import math


REV,NET,EMP="Revenue","Net profit / loss","Employees"
METRICS=(REV,NET,EMP)
BLUE="#4055cb"
TEAL="#007876"
GREEN="#087847"
RED="#be3343"
INK="#16294a"

def collect(name,key,lo,hi):
    offline=name.lower().rstrip(".") in ("infosys","infosys ltd","infosys limited")
    d=dict(name="Infosys Limited" if offline else name,details={},logo=None,rows=[],refs={},offline=offline)
    if offline:
        d.update(details={"Founded":"1981","Founders":"N. R. Narayana Murthy and six fellow engineers","Headquarters":"Bengaluru, India"},refs=SOURCES.copy())
        for yr,values in DATA.items():
            if lo<=yr<=hi:
                for metric,value in zip(METRICS,values):
                    d["rows"].append({"Year":str(yr),"Metric":metric,"Reported value":str(value if metric==EMP else value*1000000),"Unit":"people" if metric==EMP else "USD"})
        st.caption("Infosys • offline data for FY2022–26")
        if not st.checkbox("Add Wikidata profile and logo",key="extra"+key):return d
    try:
        hits=api(action="wbsearchentities",search=name,language="en",limit=8)["search"]
        choices={h["id"]:h.get("label",name)+" · "+h.get("description","")+" · "+h["id"] for h in hits}
        if not choices:st.warning("No matches. Try a legal name.")
        else:
            q=st.selectbox("Confirm "+name,list(choices),format_func=choices.get,index=None,key="pick"+key+name)
            if q:
                details,rows,logo=profile(q,lo,hi)
                d["refs"]["Wikidata "+q]="https://www.wikidata.org/wiki/"+q
                d["logo"]=logo
                if not offline:
                    d.update(name=next(h.get("label",name) for h in hits if h["id"]==q),rows=rows,details=details)
                elif details["Founders"]!="Unavailable":d["details"]["Founders"]=details["Founders"]
                d["qid"]=q
    except (requests.RequestException,ValueError,KeyError,TypeError,AttributeError):
        st.warning("Wikidata unavailable. Try again later or use the research links.")
    return d if offline or d.get("qid") else None

def normalize(rows,currency,rate):
    buckets=defaultdict(set)
    for r in rows:
        y,m,u=r["Year"],r["Metric"],r["Unit"]
        if not y.isdigit():continue
        try:v=float(r["Reported value"])
        except (TypeError,ValueError):continue
        if not math.isfinite(v):continue
        if m!=EMP:
            u={"United States dollar":"USD","Indian rupee":"INR"}.get(u,u)
            if u=="USD" and currency=="INR":v*=rate
            elif u!=currency:continue
        buckets[int(y),m].add(v)
    return {k:next(iter(v)) for k,v in buckets.items() if len(v)==1}

def display(v,m,cur):
    if v is None:return "—"
    if m==EMP:return f"{v:,.0f}"
    scale,suffix=(1e7," cr") if cur=="INR" else (1e9,"B")
    if 0<abs(v)<scale/100:return f"{cur} {v:,.2f}"
    return f"{cur} {v/scale:,.2f}{suffix}"

def years(d):return sorted({y for y,m in d["values"]})
def growth(d,y):
    a,b=[d["values"].get((i,EMP)) for i in (y-1,y)]
    return f"{(b/a-1)*100:+.1f}%" if a and b is not None else "—"

def card(d,cur):
    with st.container(border=True):
        if d["logo"]:
            filename=quote(d["logo"],safe="")
            st.image("https://commons.wikimedia.org/wiki/Special:FilePath/"+filename+"?width=180",width=105)
            st.markdown("[Logo license](https://commons.wikimedia.org/wiki/File:"+filename+")")
        st.subheader(d["label"],anchor=False)
        for k,v in d["details"].items():st.text(k+" · "+v)
        for m in METRICS:
            year=max((y for y,t in d["values"] if t==m),default=None)
            v=d["values"].get((year,m))
            color=(RED if v<0 else GREEN) if m==NET and v else INK
            st.markdown(f'<div style="background:#f2f5fb;border-radius:12px;padding:12px 18px;color:#445676">{m} · {year or "No dated figure"}<br><b style="font-size:23px;color:{color}">{display(v,m,cur)}</b></div>',unsafe_allow_html=True)
        if d["offline"]:
            st.caption("Initial capital US$250 in Pune. Banks 2000 relaunched as Finacle. Budget unavailable.")
            if 2026 in years(d):st.caption("FY2026 hires by level • Junior 33,136 · Middle 34,890 · Senior 5,486. Levels do not identify fresher status.")
        with st.expander("Sources and original figures"):
            for title,url in d["refs"].items():st.markdown(f"[{title}]({url})")
            if d["rows"]:st.dataframe(d["rows"],hide_index=True)

def chart(ds,m,cur):
    points=[]
    for d in ds:
        segment=0
        prev=None
        for y in years(d):
            v=d["values"].get((y,m))
            if v is None:continue
            if y-1!=prev:segment+=1
            points.append(dict(Year=str(y),Company=d["label"],Amount=v,Value=display(v,m,cur),segment=segment))
            prev=y
    st.write("**"+m+(" · "+cur if m!=EMP else " · headcount")+"**")
    if not points:
        st.caption("No comparable figures in this period.")
        return
    enc={"x":{"field":"Year","type":"ordinal","title":None,"axis":{"labelAngle":0}},
         "y":{"field":"Amount","type":"quantitative","title":None,"axis":{"format":"~s"}},
         "color":{"field":"Company","type":"nominal","scale":{"domain":[d["label"] for d in ds],"range":[BLUE,TEAL]},"legend":{"orient":"bottom","title":None}},
         "tooltip":[{"field":k,"type":"nominal"} for k in ("Company","Year","Value")]}
    if m==EMP:enc["xOffset"]={"field":"Company"}
    else:enc["detail"]={"field":"segment","type":"nominal"}
    layers=[{"mark":{"type":"bar","cornerRadiusEnd":4} if m==EMP else {"type":"line","strokeWidth":3},"encoding":enc}]
    if m!=EMP:
        dot=dict(enc)
        if m==NET:
            dot["fill"]={"condition":{"test":"datum.Amount < 0","value":RED},"value":GREEN}
        layers.append({"mark":{"type":"point","filled":True,"size":85},"encoding":dot})
    st.vega_lite_chart({"data":{"values":points},"height":220,"layer":layers},use_container_width=True)

def pdf(ds,cur,note,lo,hi):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor
    out=BytesIO()
    c=Canvas(out,pagesize=(595,842))
    c.setTitle("Talent Market Scout | Company research")
    def txt(x,y,s,size=10,color=INK,b=False,w=515):
        font="Helvetica-Bold" if b else "Helvetica"
        s=str(s).encode("cp1252","replace").decode("cp1252")
        if c.stringWidth(s,font,size)>w:
            while s and c.stringWidth(s+"...",font,size)>w:s=s[:-1]
            s+="..."
        c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,y,s)
    def page(title):
        c.setFillColor(HexColor(INK));c.rect(0,736,595,106,fill=1,stroke=0)
        txt(36,807,"TALENT MARKET SCOUT     /     COMPANY RESEARCH",10,"#80e7db",True)
        txt(36,764,title,21,"#ffffff",True)
        txt(36,710,f"{lo}–{hi}    /    {note}",10)
        txt(36,36,"Global figures • Fiscal periods may differ. Missing figures are not zero.",9)
        txt(525,36,c.getPageNumber(),10)
    for d in ds:
        ys=years(d)
        for i in range(0,max(len(ys),1),16):
            page(d["label"])
            for j,k in enumerate(("Founded","Headquarters","Founders")):
                txt(36,676-j*22,k,10,BLUE,True)
                txt(132,676-j*22,d["details"].get(k,"—"),10,w=424)
            xs=[36,88,234,380,488]
            for x,h in zip(xs,["Year","Revenue","Net profit / loss","Employees","YoY staff"]):txt(x,585,h,10,INK,True)
            if not ys:txt(36,550,"No comparable dated figures.")
            for n,y in enumerate(ys[i:i+16]):
                pos=557-23*n
                if n%2==0:
                    c.setFillColor(HexColor("#eef3fb"));c.rect(30,pos-6,535,22,fill=1,stroke=0)
                txt(36,pos,y)
                for j,m in enumerate(METRICS):
                    v=d["values"].get((y,m))
                    txt(xs[j+1],pos,display(v,m,cur),9,(GREEN if v>0 else RED) if m==NET and v else INK,w=xs[j+2]-xs[j+1]-6)
                txt(xs[-1],pos,growth(d,y),9)
            if 1<=len(ys)<=8:
                for j,m in enumerate(METRICS):
                    x=36+178*j
                    vals=[(yr,d["values"][yr,m]) for yr in ys if (yr,m) in d["values"]]
                    if not vals:continue
                    txt(x,332,m,10,BLUE,True)
                    low=min([0]+[v for yr,v in vals])
                    high=max([0]+[v for yr,v in vals])
                    scale=80/(high-low or 1)
                    base=229-low*scale
                    c.setStrokeColor(HexColor("#abb9cf"));c.line(x,base,x+151,base)
                    for yr,v in vals:
                        xx=x+7+(yr-ys[0])*135/max(1,ys[-1]-ys[0])
                        c.setFillColor(HexColor((RED if v<0 else GREEN) if m==NET else (BLUE if m==REV else TEAL)))
                        c.rect(xx-5,min(base,base+v*scale),10,abs(v)*scale,fill=1,stroke=0)
                    txt(x,211,ys[0],8)
                    if ys[-1]!=ys[0]:txt(x+127,211,ys[-1],8)
            txt(36,182,"SOURCES    /    CLICK TO OPEN",9,TEAL,True)
            for j,(k,url) in enumerate(d["refs"].items()):
                x=36+(j%2)*265;y=159-20*(j//2)
                txt(x,y,k,9,BLUE,w=245);c.linkURL(url,(x,y-3,x+245,y+10),relative=0)
            txt(36,66,"B = billion. cr = crore. YoY compares consecutive years only. Verify community data with filings.",9)
            c.showPage()
    c.save()
    return out.getvalue()

def links(name,role,city,lo,hi):
    st.divider()
    st.write("**Further research**")
    st.caption("These buttons open Google searches. Figures for funding, fresher and experienced hires, layoffs and budgets are unverified here. Missing figures do not mean zero. Confirm interviews and working days for your office.")
    cols=st.columns(2)
    for i,(label,term) in enumerate([
        ("Founders and funding","founders funding rounds investor relations"),
        ("Annual results","annual report revenue net income"),
        ("Projects and budgets","project history budget disclosures"),
        ("Hiring by experience","freshers lateral hires annual report"),
        ("Layoffs","layoffs confirmed workforce reductions"),
        ("Selection process",role+" "+city+" official careers interview process"),
        ("Working days",role+" "+city+" work week office policy")]):
        period=f" {lo}..{hi}" if i in (1,3,4) else ""
        cols[i%2].link_button(label,"https://www.google.com/search?"+urlencode({"q":name+" "+term+period}))

def company_panel():
    st.subheader("Company research")
    st.caption("Compare global results • Infosys has an offline report. Other names go to Wikidata. No Gemini requests.")
    with st.form("compare_form"):
        a,b=st.columns(2)
        name=a.text_input("Company","Infosys",max_chars=100).strip()
        other=b.text_input("Compare with (optional)",placeholder="Microsoft",max_chars=100).strip()
        role=a.text_input("Target role","Python Developer")
        city=b.text_input("Office city and country","Hyderabad, India")
        now=date.today().year
        lo,hi=st.slider("Reporting years",1900,now,(now-4,now))
        if st.form_submit_button("Research company",type="primary"):
            st.session_state["scout_compare"]=(name,other,role,city,lo,hi)
    if "scout_compare" not in st.session_state:return
    name,other,role,city,lo,hi=st.session_state["scout_compare"]
    if not name:
        st.warning("Enter the first company.")
        return
    names=[name]+([other] if other and other.casefold()!=name.casefold() else [])
    ds=[]
    for i,(col,n) in enumerate(zip(st.columns(len(names)),names)):
        with col:
            d=collect(n,str(i),lo,hi)
            if d:
                if ds and ((d.get("qid") and d["qid"]==ds[0].get("qid")) or (d["offline"] and ds[0]["offline"])):
                    st.warning("Same company selected twice. Showing it once.")
                else:
                    d["label"]=("AB"[i]+" · " if len(names)>1 else "")+d["name"]
                    ds.append(d)
    if ds:
        cur=st.radio("Currency",["USD","INR"],horizontal=True)
        rate=1
        if cur=="INR":
            rate=st.number_input("INR per US dollar • enter your chosen rate",min_value=0.0,value=0.0,format="%.4f",step=0.01)
            if rate<=0:
                st.info("Enter a positive rate to convert USD amounts or select USD.")
                return
        note="USD • B = billion" if cur=="USD" else f"INR • cr = crore • 1 USD = {rate:.4f} INR (manual, all years)"
        st.caption(note+" • Native INR figures remain unchanged. Rates are not historical.")
        for col,d in zip(st.columns(len(ds)),ds):
            d["values"]=normalize(d["rows"],cur,rate)
            with col:card(d,cur)
        st.caption("Figures are global. Wikidata years use observation dates. Infosys uses March year-end. Missing years, unsupported currencies and conflicting values are omitted from charts. Verify figures against filings.")
        if len(ds)<len(names):st.info("Only one company is displayed. Confirm a different second company above for comparison.")
        try:
            payload=pdf(ds,cur,note,lo,hi)
            st.download_button("Download PDF report",payload,f"scout_{lo}_{hi}_{cur}.pdf","application/pdf")
        except ImportError:
            st.info("For PDF export, run python -m pip install reportlab in your virtual environment and restart.")
        left,right=st.columns(2)
        with left:chart(ds,REV,cur)
        with right:chart(ds,NET,cur)
        chart(ds,EMP,cur)
        rows=[]
        for y in sorted(set().union(*(years(d) for d in ds)),reverse=True):
            for d in ds:
                rows.append({"Year":str(y),"Company":d["label"],**{m:display(d["values"].get((y,m)),m,cur) for m in METRICS},"Employee growth YoY":growth(d,y)})
        if rows:
            st.dataframe(rows,hide_index=True)
            st.caption("Employee growth compares consecutive years. A dash indicates insufficient data.")
    for n in names:
        with st.expander("Research links • "+n,expanded=not ds):links(n,role,city,lo,hi)
