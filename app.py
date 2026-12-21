"""Streamlit interface for a fictional, reproducible grant portfolio."""
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from analysis_engine import EXAMPLES, execute, local_plan, model_plan

st.set_page_config(page_title="AI Decision Support Assistant", layout="wide", page_icon="📊")
load_dotenv(Path(__file__).with_name(".env"))
dsn = os.getenv("DEMO_POSTGRES_DSN", "")
configured = bool(os.getenv("GROQ_API_KEY") and os.getenv("GROQ_MODEL"))
st.markdown("""
<style>
.block-container {max-width:1260px;padding:2.3rem 3rem 3.5rem}
header[data-testid="stHeader"] {background:transparent;height:0}
h1 {letter-spacing:-1.5px;font-size:2.35rem!important;padding:0 0 .35rem!important}
h3 {font-size:1.1rem!important;letter-spacing:-.02rem;padding:.2rem 0!important}
.tag {padding-top:10px;font-size:12px;color:#08685f;letter-spacing:1.8px;font-weight:750}
.st-key-banner {border-top:4px solid #09786e}
[data-testid="stMetric"] {border:1px solid #dce5eb;border-radius:14px;background:white;padding:13px 20px}
[data-testid="stMetricValue"] {font-weight:650;font-size:1.75rem;color:#143853}
[data-testid="stVerticalBlockBorderWrapper"] {background:white;border-radius:14px}
[data-testid="stBaseButton-primaryFormSubmit"] {font-weight:600}
small {color:#50667b}
</style>
""", unsafe_allow_html=True)

with st.container(key="banner"):
    st.markdown('<div class="tag">DECISION LAB &nbsp; / &nbsp; GRANT ANALYTICS</div>', unsafe_allow_html=True)
    st.title("AI Decision Support Assistant")
    st.caption("Explore fictional programs across four regions  ·  Synthetic data  ·  January – December 2025")

cloud = False
if configured:
    cloud = st.toggle("Use Groq for planning", help="Sends the question and relevant prior plan to Groq.")
    if cloud:
        st.caption("Only enter fictional questions. Your prompt and follow-up context will be sent to Groq.")


def preset(text):
    st.session_state.question = text


if "question" not in st.session_state:
    preset(EXAMPLES[0])
with st.form("question_form", border=False):
    left, right = st.columns([6, 1])
    question = left.text_input("Ask about the demo", key="question", label_visibility="collapsed",
                               max_chars=300, placeholder="Ask a question about 2025")
    run = right.form_submit_button("Analyze", type="primary", use_container_width=True)
for col, text, sample in zip(st.columns(4), [
        "Monthly overview", "Reach by region", "September grants", "Atlas in the North"], EXAMPLES):
    col.button(text, on_click=preset, args=(sample,), use_container_width=True, help=sample)
st.caption("Choose an example and select Analyze. Follow up with “By region” or “Add people”.")

if run or "result" not in st.session_state:
    try:
        planner = model_plan if cloud else local_plan
        plan = planner(question, st.session_state.get("prior"))
        result = execute(plan, dsn)
        st.session_state.result = (question, plan, result, "Groq" if cloud else "Local")
        st.session_state.prior = plan
    except (ValueError, TypeError, KeyError, IndexError):
        st.warning("Try a 2025 example above. Use one grouping and one value per filter.")
        st.stop()
    except Exception:
        st.error("The analysis could not run. Check the optional connection settings and try again.")
        st.stop()

prompt, plan, (rows, sql, args, steps, elapsed), mode = st.session_state.result
if not rows:
    st.info("No groups matched those filters.")
    st.stop()
df = pd.DataFrame(rows)
group = plan.group
if group == "period":
    df[group] = pd.to_datetime(df[group]).dt.strftime("%b")
labels = {"period": "Month", "program": "Program", "region": "Region",
          "people": "People", "households": "Households", "credits": "Credits"}
metric = "credits" if "credits" in plan.metrics else plan.metrics[0]
scope = "  ·  ".join([plan.program or "All programs", plan.region or "All regions", plan.month or "2025"])
st.subheader(prompt)
st.caption(f"{scope}  ·  {mode} planner  ·  {'PostgreSQL' if dsn else 'SQLite'}")
if df[list(plan.metrics)].isna().any().any():
    st.error("Inconsistent grant records. Check the synthetic ledger.")
    st.stop()
peak = df.loc[df[metric].idxmax()]
a, b, c = st.columns(3)
if metric == "credits":
    a.metric("Total credits", f"{df[metric].sum():,}")
else:
    a.metric(f"Average {metric} per {labels[group].lower()}", f"{df[metric].mean():,.1f}")
b.metric("Highest " + labels[group].lower(), str(peak[group]))
c.metric(f"Peak {metric}", f"{peak[metric]:,}")

chart_col, table_col = st.columns([1.48, 1])
with chart_col, st.container(border=True):
    st.subheader(f"{labels[metric]} by {labels[group].lower()}")
    x = alt.X(f"{group}:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, labelPadding=9))
    y = alt.Y(f"{metric}:Q", title=None, axis=alt.Axis(format="~s", tickCount=5))
    base = alt.Chart(df).encode(x=x, y=y, tooltip=[group, *plan.metrics])
    if group == "period" and len(df) > 1:
        fill = alt.Gradient(gradient="linear", x1=0, x2=0, y1=0, y2=1, stops=[
            alt.GradientStop(color="#87d8ca", offset=0), alt.GradientStop(color="#f7fbfb", offset=1)])
        chart = base.mark_area(color=fill, opacity=.62) + base.mark_line(
            color="#087c71", strokeWidth=3, point=alt.OverlayMarkDef(filled=True, size=56))
    else:
        chart = base.mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5, size=54).encode(
            color=alt.condition(alt.datum[metric] == int(peak[metric]), alt.value("#087c71"), alt.value("#6a99b7")))
    st.altair_chart(chart.properties(height=322 if len(df) > 5 else 225).configure_view(stroke=None).configure_axis(
        domain=False, gridColor="#e0e9ed", labelColor="#42596e", ticks=False), use_container_width=True)
with table_col, st.container(border=True):
    st.subheader("Group details")
    display = df.rename(columns=labels)
    st.dataframe(display, hide_index=True, width="stretch", height=min(280, 38+35*len(df)),
                 key="table_" + "_".join(display.columns),
                 column_config={labels[m]: st.column_config.NumberColumn(format="localized", width=115)
                                for m in plan.metrics})
    st.download_button("Download CSV", display.to_csv(index=False), "synthetic-summary.csv", "text/csv")
with st.expander(f"Query and execution plan  ·  {elapsed:.1f} ms"):
    st.code(sql, language="sql")
    st.write("Bound values", args)
    st.code("\n".join(steps), language="text")
    st.caption("Time covers the SELECT and row retrieval. Planning and data generation are excluded.")
