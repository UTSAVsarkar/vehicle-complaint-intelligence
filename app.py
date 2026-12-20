import html
import os
import random
from datetime import datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
try:  # Streamlit Cloud: copy secrets into the environment
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:
    pass

from app.analyzer import llm_status  # noqa: E402
from app.integrations import email_configured, sheets_configured  # noqa: E402
from app.pipeline import process_complaint  # noqa: E402
from app.schemas import ComplaintIn  # noqa: E402

st.set_page_config(
    page_title="Vehicle Complaint Intelligence",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------- palette ----------
INK = "#101C26"
STEEL = "#2B6CA3"
MUTED = "#5E6B78"
LINE = "#D6DDE4"
SEV_ORDER = ["Low", "Medium", "High"]
SEV_COLOR = {"Low": "#2F855A", "Medium": "#E0A526", "High": "#C53030"}

SAMPLES = {
    "Brakes failing (safety)": (
        "Rahul Verma", "Mahindra XUV700 2023",
        "Twice this week the brake pedal went almost to the floor on the highway. "
        "I barely avoided hitting the truck in front. The car is unsafe to drive.",
    ),
    "Infotainment glitch": (
        "Sneha Kulkarni", "Hyundai Creta 2022",
        "The touchscreen freezes for a few seconds every time I connect Bluetooth. "
        "Restarting the car fixes it, but it keeps happening.",
    ),
    "Service centre experience": (
        "Amit Deshmukh", "Tata Nexon 2021",
        "My car was supposed to be ready on Monday. It is Friday, nobody at the service "
        "center answers my calls and the bill is 4,000 more than the estimate.",
    ),
    "Engine vibration": (
        "Priya Nair", "Maruti Baleno 2020",
        "There is a strong vibration and grinding noise from the engine when idling at traffic lights.",
    ),
}

# ---------- styles ----------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@500;700;800;900&family=Public+Sans:wght@400;500;600&display=swap');

html, body, [class*="css"], .stMarkdown, .stTextInput, .stTextArea, .stSelectbox { font-family: 'Public Sans', sans-serif; }
h1, h2, h3, h4 { font-family: 'Archivo', sans-serif !important; letter-spacing: -0.01em; color: #101C26; }

/* page chrome: no sidebar, no menu, no footer */
[data-testid="stSidebar"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.stApp { background: #EDF0F3; }
.block-container { padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1240px; }

/* hero: instrument-cluster band */
.vci-hero { background: #101C26; border-radius: 10px; padding: 26px 30px 24px; margin-bottom: 1.3rem;
            border-bottom: 4px solid #E0A526; display: flex; justify-content: space-between; gap: 28px; flex-wrap: wrap; }
.vci-hero h1 { font-size: 2.15rem; font-weight: 900; margin: 0; color: #FFFFFF !important; line-height: 1.1; }
.vci-hero p { margin: .5rem 0 0; color: #AEBBC7; font-size: 1rem; max-width: 56ch; line-height: 1.5; }
.vci-lamps-top { display: flex; flex-direction: column; gap: 9px; justify-content: center; min-width: 230px; }
.vci-chip { display: flex; align-items: center; gap: 10px; color: #D5DEE6; font-size: .88rem; }
.vci-dot { width: 10px; height: 10px; border-radius: 50%; background: #4A5966; flex: none; }
.vci-dot.on { background: #3FD27E; box-shadow: 0 0 0 3px rgba(63,210,126,.18); }
.vci-chip b { color: #fff; font-weight: 600; }

/* tabs */
.stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid #D6DDE4; }
.stTabs [data-baseweb="tab"] { font-family: 'Archivo', sans-serif; font-weight: 700; font-size: .98rem; padding: 10px 18px; color: #5E6B78; }
.stTabs [aria-selected="true"] { color: #101C26; }
.stTabs [data-baseweb="tab-highlight"] { background-color: #2B6CA3; height: 3px; }

/* form inputs */
.stTextInput input, .stTextArea textarea, div[data-baseweb="select"] > div { border-radius: 6px !important; }
.stButton > button[kind="primary"] { background: #2B6CA3; border: 0; border-radius: 6px; font-family: 'Archivo', sans-serif;
                                     font-weight: 700; padding: .65rem 1rem; }
.stButton > button[kind="primary"]:hover { background: #1F5584; }

/* result card */
.vci-panel { background: #FFFFFF; border: 1px solid #D6DDE4; border-radius: 8px; padding: 22px 24px; }
.vci-id { color: #5E6B78; font-size: .86rem; margin-bottom: 12px; }
.vci-sevbar { display: flex; gap: 8px; margin: 2px 0 20px; }
.vci-seg { flex: 1; text-align: center; padding: 11px 0; border-radius: 5px; font-family: 'Archivo', sans-serif;
           font-weight: 700; font-size: .95rem; background: #EEF1F4; color: #8E99A5; border: 1px solid #E0E5EA; }
.vci-seg.on { color: #fff; border-color: transparent; }
.vci-row { display: flex; gap: 32px; margin: 4px 0 14px; flex-wrap: wrap; }
.vci-k { color: #5E6B78; font-size: .82rem; margin-bottom: 2px; }
.vci-v { font-weight: 600; font-size: 1.04rem; color: #101C26; }
.vci-block { border-top: 1px solid #E3E8ED; padding-top: 12px; margin-top: 10px; line-height: 1.5; }
.vci-alert { background: #FDECEC; border: 1px solid #F3B4B4; color: #8B1D1D; padding: 11px 14px; border-radius: 5px; font-weight: 500; margin-top: 14px; }
.vci-ok { background: #EAF5EE; border: 1px solid #B7DEC5; color: #1E5B38; padding: 11px 14px; border-radius: 5px; margin-top: 14px; }
.vci-empty { color: #5E6B78; padding: 56px 12px; text-align: center; line-height: 1.6; }

/* dashboard */
.kpi { background: #fff; border: 1px solid #D6DDE4; border-top: 3px solid var(--a); border-radius: 4px; padding: 14px 16px 12px; height: 100%; }
.kpi-l { color: #5E6B78; font-size: .82rem; }
.kpi-v { font-family: 'Archivo', sans-serif; font-weight: 800; font-size: 2rem; color: #101C26; line-height: 1.15; margin-top: 2px; }
.kpi-s { color: #5E6B78; font-size: .8rem; margin-top: 2px; }
.insight { background: #fff; border: 1px solid #D6DDE4; border-left: 4px solid #2B6CA3; border-radius: 4px; padding: 12px 16px;
           color: #2B3945; font-size: .95rem; line-height: 1.55; margin: 14px 0 6px; }
.insight b { color: #101C26; }
.cardtitle { font-family: 'Archivo', sans-serif; font-weight: 700; font-size: 1.02rem; color: #101C26; margin: 0 0 2px; }
.cardsub { color: #5E6B78; font-size: .82rem; margin-bottom: 8px; }
[data-testid="stVerticalBlockBorderWrapper"] { background: #fff; border-radius: 8px; border-color: #D6DDE4 !important; }
div[data-testid="stMetricValue"] { font-family: 'Archivo', sans-serif; font-weight: 800; }

/* how it works */
.flow { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; margin: 6px 0 22px; }
.step { background: #fff; border: 1px solid #D6DDE4; border-radius: 6px; padding: 16px 18px; }
.step h4 { margin: 0 0 6px; font-size: 1rem; }
.step p { margin: 0; color: #3C4A57; font-size: .92rem; line-height: 1.5; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------- state ----------
st.session_state.setdefault("history", [])
st.session_state.setdefault("last", None)
st.session_state.setdefault("demo", [])


# ---------- helpers ----------
def esc(v) -> str:
    return html.escape(str(v)) if v not in (None, "") else "n/a"


def make_demo(n: int = 40) -> list:
    rnd = random.Random(7)
    pool = {
        "Mechanical": ["Brakes", "Engine", "Suspension", "Transmission", "Steering", "Clutch"],
        "Electrical": ["Infotainment", "Battery", "Wiring", "Sensors", "Lighting"],
        "Service": ["Service centre", "Billing", "Delivery delay", "Spare parts"],
    }
    vehicles = ["Mahindra XUV700 2023", "Hyundai Creta 2022", "Tata Nexon 2021", "Maruti Baleno 2020",
                "Kia Seltos 2022", "Toyota Innova 2021"]
    names = ["Rahul V.", "Sneha K.", "Amit D.", "Priya N.", "Vikram S.", "Neha P.", "Arjun M.", "Kavita R."]
    now = datetime.now()
    rows = []
    for i in range(n):
        issue = rnd.choices(list(pool), weights=[5, 3, 2])[0]
        comp = rnd.choice(pool[issue])
        if issue == "Mechanical":
            sev = rnd.choices(SEV_ORDER, weights=[2, 4, 4])[0]
        elif issue == "Electrical":
            sev = rnd.choices(SEV_ORDER, weights=[4, 5, 1])[0]
        else:
            sev = rnd.choices(SEV_ORDER, weights=[5, 4, 0.4])[0]
        if comp == "Brakes":
            sev = "High"
        src = rnd.choices(["groq-llama", "rules-fallback"], weights=[9, 1])[0]
        rows.append({
            "complaint_id": f"DEMO-{i + 1:03d}",
            "customer_name": rnd.choice(names),
            "vehicle": rnd.choice(vehicles),
            "issue_type": issue,
            "severity": sev,
            "affected_component": comp,
            "summary": f"{comp} concern reported by customer ({issue.lower()}).",
            "safety_critical": sev == "High" and issue == "Mechanical",
            "escalate": sev == "High",
            "latency_ms": int(rnd.gauss(780, 190)) if src != "rules-fallback" else rnd.randint(8, 30),
            "source": src,
            "analysed_at": now - timedelta(days=rnd.randint(0, 13), hours=rnd.randint(0, 23)),
        })
    return rows


def chip(label: str, on: bool, detail: str = "") -> str:
    state = "on" if on else ""
    text = f"<b>{esc(label)}</b> {esc(detail)}" if detail else f"<b>{esc(label)}</b>"
    return f'<div class="vci-chip"><span class="vci-dot {state}"></span><span>{text}</span></div>'


def kpi(label: str, value, sub: str = "", accent: str = INK) -> str:
    return (f'<div class="kpi" style="--a:{accent}"><div class="kpi-l">{esc(label)}</div>'
            f'<div class="kpi-v">{value}</div><div class="kpi-s">{sub}</div></div>')


def sev_color_enc(title=None, legend=True):
    return alt.Color(
        "severity:N",
        scale=alt.Scale(domain=SEV_ORDER, range=[SEV_COLOR[s] for s in SEV_ORDER]),
        legend=alt.Legend(orient="bottom", title=title, labelFont="Public Sans", symbolType="square") if legend else None,
    )


def style(chart: alt.Chart, height: int = 240) -> alt.Chart:
    return (
        chart.properties(height=height)
        .configure(background="transparent")
        .configure_view(stroke=None)
        .configure_axis(grid=True, gridColor="#E8ECF0", domain=False, tickSize=0, labelColor="#3C4A57",
                        labelFont="Public Sans", labelPadding=6, titleColor="#5E6B78")
        .configure_legend(labelColor="#3C4A57", labelFont="Public Sans")
    )


def render_result(res: dict) -> None:
    sev = res["severity"]
    segs = "".join(
        f'<div class="vci-seg{" on" if s == sev else ""}" '
        f'style="{"background:" + SEV_COLOR[s] if s == sev else ""}">{s}</div>'
        for s in SEV_ORDER
    )
    if res.get("escalate"):
        if res.get("escalation_email_sent"):
            banner = '<div class="vci-alert">Safety-critical. Escalation email sent to the service manager.</div>'
        else:
            banner = ('<div class="vci-alert">Safety-critical. Needs immediate escalation '
                      "(email is not configured, so none was sent).</div>")
    else:
        banner = '<div class="vci-ok">No escalation needed. Logged for routine follow-up.</div>'
    logged = "Logged to Google Sheets." if res.get("logged_to_sheets") else "Not logged to Google Sheets (not configured)."
    card = (
        '<div class="vci-panel">'
        f'<div class="vci-id">Case {esc(res["complaint_id"])}, analysed in {res["latency_ms"]} ms by {esc(res["source"])}</div>'
        f'<div class="vci-sevbar">{segs}</div>'
        '<div class="vci-row">'
        f'<div><div class="vci-k">Issue type</div><div class="vci-v">{esc(res["issue_type"])}</div></div>'
        f'<div><div class="vci-k">Affected component</div><div class="vci-v">{esc(res["affected_component"])}</div></div>'
        f'<div><div class="vci-k">Safety critical</div><div class="vci-v">{"Yes" if res["safety_critical"] else "No"}</div></div>'
        "</div>"
        f'<div class="vci-block"><div class="vci-k">Summary</div><div>{esc(res["summary"])}</div></div>'
        f'<div class="vci-block"><div class="vci-k">Recommended action</div><div>{esc(res["recommended_action"])}</div></div>'
        f"{banner}"
        f'<div class="vci-id" style="margin-top:14px">{logged}</div></div>'
    )
    st.markdown(card, unsafe_allow_html=True)


# ---------- header (status lives here, no sidebar) ----------
provider, model, llm_on = llm_status()
chips = (
    chip("Model", llm_on, f"{model} on {provider}" if llm_on else "none (rules fallback)")
    + chip("Google Sheets logging", sheets_configured(), "on" if sheets_configured() else "off")
    + chip("Escalation email", email_configured(), "on" if email_configured() else "off")
)
st.markdown(
    '<div class="vci-hero"><div><h1>Vehicle Complaint Intelligence</h1>'
    "<p>Paste a customer complaint. It is classified by issue type and severity, logged, "
    "and escalated to a person when the risk is high.</p></div>"
    f'<div class="vci-lamps-top">{chips}</div></div>',
    unsafe_allow_html=True,
)
if not llm_on:
    st.caption("Add GROQ_API_KEY to .env to use the LLM. Free key: console.groq.com/keys")

tab_analyze, tab_dash, tab_how = st.tabs(["Analyze a complaint", "Dashboard", "How it works"])

# ---------- analyze ----------
with tab_analyze:
    left, right = st.columns([1.05, 1], gap="large")

    with left:
        sample = st.selectbox("Start from an example", ["Write my own"] + list(SAMPLES.keys()))
        name, vehicle, text = SAMPLES.get(sample, ("", "", ""))
        c1, c2 = st.columns(2)
        customer = c1.text_input("Customer name", value=name, key=f"n_{sample}")
        veh = c2.text_input("Vehicle", value=vehicle, key=f"v_{sample}")
        email = st.text_input("Customer email (optional)", key=f"e_{sample}")
        complaint = st.text_area("Complaint", value=text, height=190, key=f"c_{sample}",
                                 placeholder="Describe what happened, in the customer's own words.")
        go = st.button("Analyze complaint", type="primary", use_container_width=True)

        if go:
            if len(complaint.strip()) < 10:
                st.error("Enter at least 10 characters of complaint text.")
            else:
                try:
                    with st.spinner("Running the pipeline..."):
                        result = process_complaint(ComplaintIn(
                            complaint_text=complaint, customer_name=customer or None,
                            vehicle=veh or None, contact_email=email or None))
                    res = result.model_dump(mode="json")
                    res["analysed_at"] = datetime.now()
                    st.session_state.last = res
                    st.session_state.history.append(res)
                except Exception as e:
                    st.error(f"The pipeline failed: {e}")

    with right:
        if st.session_state.last:
            render_result(st.session_state.last)
        else:
            st.markdown(
                '<div class="vci-panel vci-empty">Submit a complaint and the analysis appears here:<br>'
                "severity, affected component, summary and the recommended action.</div>",
                unsafe_allow_html=True,
            )

# ---------- dashboard ----------
with tab_dash:
    all_rows = st.session_state.demo + st.session_state.history

    if not all_rows:
        st.markdown(
            '<div class="vci-panel vci-empty">No complaints analysed in this session yet.<br>'
            "Submit one on the first tab, or load sample data to preview the dashboard.</div>",
            unsafe_allow_html=True,
        )
        if st.button("Load sample data"):
            st.session_state.demo = make_demo()
            st.rerun()
    else:
        full = pd.DataFrame(all_rows)
        full["analysed_at"] = pd.to_datetime(full["analysed_at"])
        full["escalate"] = full["escalate"].astype(bool)
        full["safety_critical"] = full["safety_critical"].astype(bool)

        # filters
        f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.6, 0.9], vertical_alignment="bottom")
        sev_sel = f1.multiselect("Severity", SEV_ORDER, default=SEV_ORDER)
        issue_sel = f2.multiselect("Issue type", sorted(full["issue_type"].unique()),
                                   default=sorted(full["issue_type"].unique()))
        query = f3.text_input("Search", placeholder="Customer, vehicle, component, summary")
        if st.session_state.demo:
            if f4.button("Clear sample data", use_container_width=True):
                st.session_state.demo = []
                st.rerun()
        else:
            if f4.button("Load sample data", use_container_width=True):
                st.session_state.demo = make_demo()
                st.rerun()

        df = full[full["severity"].isin(sev_sel) & full["issue_type"].isin(issue_sel)].copy()
        if query.strip():
            q = query.strip().lower()
            hay = (df[["customer_name", "vehicle", "affected_component", "summary", "issue_type"]]
                   .fillna("").astype(str).agg(" ".join, axis=1).str.lower())
            df = df[hay.str.contains(q, regex=False)]

        if df.empty:
            st.info("No complaints match these filters. Widen the filters to see data.")
        else:
            df = df.sort_values("analysed_at").reset_index(drop=True)
            total = len(df)
            high = int((df["severity"] == "High").sum())
            esc_n = int(df["escalate"].sum())
            safety = int(df["safety_critical"].sum())
            avg_ms = int(df["latency_ms"].mean())
            llm_share = int(round(100 * (~df["source"].isin(["rules-fallback"])).mean()))

            # KPI row
            k = st.columns(5)
            k[0].markdown(kpi("Complaints", total, "in current view", INK), unsafe_allow_html=True)
            k[1].markdown(kpi("High severity", high, f"{round(100 * high / total)}% of total", SEV_COLOR["High"]),
                          unsafe_allow_html=True)
            k[2].markdown(kpi("Escalated", esc_n, f"{round(100 * esc_n / total)}% escalation rate", "#B45309"),
                          unsafe_allow_html=True)
            k[3].markdown(kpi("Safety critical", safety, "brakes, fire, steering and similar", "#7B2D8E"),
                          unsafe_allow_html=True)
            k[4].markdown(kpi("Avg. analysis time", f"{avg_ms} ms", f"{llm_share}% answered by the LLM", STEEL),
                          unsafe_allow_html=True)

            # auto insight
            top_issue = df["issue_type"].value_counts().idxmax()
            top_issue_n = int(df["issue_type"].value_counts().max())
            hi = df[df["severity"] == "High"]
            risk_line = ""
            if not hi.empty:
                hc = hi["affected_component"].value_counts()
                risk_line = (f" The component behind most high-severity cases is <b>{esc(hc.idxmax())}</b> "
                             f"({int(hc.max())} of {high}).")
            st.markdown(
                f'<div class="insight"><b>{esc(top_issue)}</b> is the most common issue type '
                f"({top_issue_n} of {total}).{risk_line}</div>",
                unsafe_allow_html=True,
            )
            st.write("")

            # row 1: severity donut | issue type stacked | heatmap
            r1a, r1b, r1c = st.columns([1, 1.15, 1])
            with r1a:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Severity mix</div>'
                                '<div class="cardsub">Share of cases by risk level</div>', unsafe_allow_html=True)
                    sev_df = (df["severity"].value_counts().reindex(SEV_ORDER).fillna(0).astype(int)
                              .rename_axis("severity").reset_index(name="count"))
                    donut = alt.Chart(sev_df).mark_arc(innerRadius=62, outerRadius=98, stroke="#fff", strokeWidth=2).encode(
                        theta="count:Q", color=sev_color_enc(),
                        order=alt.Order("severity:N", sort="ascending"),
                        tooltip=["severity:N", "count:Q"])
                    centre = alt.Chart(pd.DataFrame({"t": [str(total)]})).mark_text(
                        size=30, fontWeight=800, font="Archivo", color=INK).encode(text="t:N")
                    st.altair_chart(style(donut + centre, 250), use_container_width=True)
            with r1b:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Issue type by severity</div>'
                                '<div class="cardsub">Where the serious cases come from</div>', unsafe_allow_html=True)
                    bars = alt.Chart(df).mark_bar(cornerRadiusEnd=3, size=26).encode(
                        y=alt.Y("issue_type:N", sort="-x", title=None),
                        x=alt.X("count():Q", title=None, axis=alt.Axis(tickMinStep=1)),
                        color=sev_color_enc(),
                        order=alt.Order("severity:N", sort="descending"),
                        tooltip=["issue_type:N", "severity:N", "count():Q"])
                    st.altair_chart(style(bars, 250), use_container_width=True)
            with r1c:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Risk heatmap</div>'
                                '<div class="cardsub">Issue type against severity</div>', unsafe_allow_html=True)
                    base = alt.Chart(df).encode(
                        x=alt.X("severity:N", sort=SEV_ORDER, title=None, axis=alt.Axis(labelAngle=0, grid=False)),
                        y=alt.Y("issue_type:N", title=None, axis=alt.Axis(grid=False)))
                    heat = base.mark_rect(cornerRadius=3, stroke="#fff", strokeWidth=3).encode(
                        color=alt.Color("count():Q", scale=alt.Scale(range=["#EAF1F7", STEEL]), legend=None),
                        tooltip=["issue_type:N", "severity:N", "count():Q"])
                    labels = base.mark_text(font="Archivo", fontWeight=700, fontSize=15).encode(
                        text="count():Q", color=alt.value(INK))
                    st.altair_chart(style(heat + labels, 250), use_container_width=True)

            # row 2: volume over time | top components
            r2a, r2b = st.columns([1.5, 1])
            span_days = (df["analysed_at"].max() - df["analysed_at"].min()).days
            with r2a:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Complaint volume</div>'
                                f'<div class="cardsub">{"Per day" if span_days >= 1 else "Per hour"}, coloured by severity</div>',
                                unsafe_allow_html=True)
                    df["bucket"] = df["analysed_at"].dt.floor("D" if span_days >= 1 else "h")
                    unit = "yearmonthdate" if span_days >= 1 else "yearmonthdatehours"
                    vol = alt.Chart(df).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
                        x=alt.X(f"{unit}(bucket):T", title=None, axis=alt.Axis(grid=False, labelAngle=0)),
                        y=alt.Y("count():Q", title=None, axis=alt.Axis(tickMinStep=1)),
                        color=sev_color_enc(),
                        order=alt.Order("severity:N", sort="descending"),
                        tooltip=[alt.Tooltip(f"{unit}(bucket):T", title="When"), "severity:N", "count():Q"])
                    st.altair_chart(style(vol, 260), use_container_width=True)
            with r2b:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Most affected components</div>'
                                '<div class="cardsub">Top 6 by number of complaints</div>', unsafe_allow_html=True)
                    comp = (df["affected_component"].fillna("n/a").value_counts().head(6)
                            .rename_axis("component").reset_index(name="count"))
                    cbar = alt.Chart(comp).mark_bar(cornerRadiusEnd=3, color=STEEL, size=18).encode(
                        y=alt.Y("component:N", sort="-x", title=None),
                        x=alt.X("count:Q", title=None, axis=alt.Axis(tickMinStep=1)),
                        tooltip=["component:N", "count:Q"])
                    ctext = cbar.mark_text(align="left", dx=5, font="Archivo", fontWeight=700, color=INK).encode(
                        text="count:Q")
                    st.altair_chart(style(cbar + ctext, 260), use_container_width=True)

            # row 3: latency | priority queue
            r3a, r3b = st.columns([1.5, 1])
            with r3a:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Analysis time per case</div>'
                                '<div class="cardsub">Milliseconds, with the average as a dashed line</div>',
                                unsafe_allow_html=True)
                    df["case_no"] = range(1, len(df) + 1)
                    line = alt.Chart(df).mark_line(color=STEEL, strokeWidth=2, point=alt.OverlayMarkDef(color=STEEL, size=40)).encode(
                        x=alt.X("case_no:Q", title="Case number (oldest first)", axis=alt.Axis(grid=False, tickMinStep=1)),
                        y=alt.Y("latency_ms:Q", title=None),
                        tooltip=["complaint_id:N", "latency_ms:Q", "source:N"])
                    avg_rule = alt.Chart(pd.DataFrame({"y": [avg_ms]})).mark_rule(
                        color="#B45309", strokeDash=[5, 4]).encode(y="y:Q")
                    st.altair_chart(style(line + avg_rule, 240), use_container_width=True)
            with r3b:
                with st.container(border=True):
                    st.markdown('<div class="cardtitle">Needs attention</div>'
                                '<div class="cardsub">Latest high-severity cases</div>', unsafe_allow_html=True)
                    queue = df[df["severity"] == "High"].sort_values("analysed_at", ascending=False).head(5)
                    if queue.empty:
                        st.markdown('<div class="vci-ok" style="margin-top:4px">No high-severity cases in this view.</div>',
                                    unsafe_allow_html=True)
                    else:
                        items = "".join(
                            '<div style="border-left:4px solid #C53030;background:#FDF5F5;padding:8px 12px;'
                            'margin-bottom:8px;border-radius:3px">'
                            f'<div style="font-weight:600;color:{INK}">{esc(r.affected_component)}, {esc(r.vehicle)}</div>'
                            f'<div style="color:{MUTED};font-size:.82rem">{esc(r.complaint_id)} '
                            f'for {esc(r.customer_name)}</div></div>'
                            for r in queue.itertuples()
                        )
                        st.markdown(items, unsafe_allow_html=True)

            # case log
            with st.container(border=True):
                st.markdown('<div class="cardtitle">Case log</div>'
                            '<div class="cardsub">Newest first. Sort by clicking a column header.</div>',
                            unsafe_allow_html=True)
                log = df.sort_values("analysed_at", ascending=False).copy()
                log["Escalated"] = log["escalate"].map({True: "Yes", False: "No"})
                log["When"] = log["analysed_at"].dt.strftime("%d %b, %H:%M")
                show = log[["complaint_id", "When", "customer_name", "vehicle", "issue_type", "severity",
                            "affected_component", "Escalated", "summary"]].rename(columns={
                    "complaint_id": "Case", "customer_name": "Customer", "vehicle": "Vehicle",
                    "issue_type": "Issue type", "severity": "Severity",
                    "affected_component": "Component", "summary": "Summary"})

                def _tint(v):
                    return {"High": "background-color:#FBE3E3;color:#8B1D1D;font-weight:600",
                            "Medium": "background-color:#FBF0D5;color:#7A5A0B;font-weight:600",
                            "Low": "background-color:#E3F3EA;color:#1E5B38;font-weight:600"}.get(v, "")

                styled = show.style.map(_tint, subset=["Severity"])
                st.dataframe(styled, use_container_width=True, hide_index=True,
                             column_config={"Summary": st.column_config.TextColumn(width="large")})
                st.download_button(
                    "Download as CSV",
                    log.drop(columns=["complaint_text", "Escalated", "When", "bucket", "case_no"], errors="ignore")
                    .to_csv(index=False),
                    "complaints.csv", "text/csv")

# ---------- how it works ----------
with tab_how:
    st.markdown(
        """
<div class="flow">
  <div class="step"><h4>1. You submit</h4><p>Press <b>Analyze</b> and <b>Streamlit</b> hands the complaint to a <b>LangChain</b> pipeline.</p></div>
  <div class="step"><h4>2. The model reads it</h4><p>LangChain builds a prompt, calls a <b>Groq</b>-hosted Llama model, and parses the answer into a validated schema: issue type, severity, component, summary, safety flag and recommended action.</p></div>
  <div class="step"><h4>3. Rules double-check</h4><p>A rules layer looks for safety wording such as brake failure or smoke. If it finds any, severity is forced to High, whatever the model said.</p></div>
  <div class="step"><h4>4. The case is logged</h4><p>The pipeline appends the result to <b>Google Sheets</b>.</p></div>
  <div class="step"><h4>5. High risk reaches a person</h4><p>If severity is High, the pipeline emails the service manager.</p></div>
  <div class="step"><h4>6. You see the result</h4><p>The structured result appears on the first tab and feeds the dashboard.</p></div>
</div>
""",
        unsafe_allow_html=True,
    )
    st.markdown(
        """
**Categories**

| Field | Values |
|---|---|
| Issue type | Mechanical, Electrical, Service |
| Severity | Low, Medium, High |

If the model endpoint is unavailable, the pipeline answers with its rules-based classifier and marks the result as `rules-fallback`.
"""
    )