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
.block-container {max-width:980px;padding-top:2rem;padding-bottom:6rem}
[data-testid="stBottomBlockContainer"] {max-width:980px}
header[data-testid="stHeader"] {height:0;background:transparent}
h1 {letter-spacing:-1px;font-size:2rem!important;padding:0!important}
.tag {font-size:12px;letter-spacing:1.8px;font-weight:750;color:#08685f}
[data-testid="stChatMessage"] {border-radius:18px;padding:1rem 1.15rem;gap:.85rem}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  align-self:flex-end;width:fit-content;max-width:90%;margin-left:auto;
  background:#def2ee;flex-direction:row-reverse}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
  background:white;border:1px solid #dbe5eb}
[data-testid="stChatMessageAvatarAssistant"] {background:#096e66;color:white}
[data-testid="stChatMessageAvatarUser"] {background:#203b54;color:white}
[data-testid="stChatInput"] {border:1px solid #b6cecf;border-radius:22px}
[data-testid="stButton"] button {border-radius:20px}
.st-key-banner {border-bottom:1px solid #dbe5eb;padding-bottom:.65rem}
</style>
""", unsafe_allow_html=True)

LABELS = {"period": "Month", "program": "Program", "region": "Region",
          "people": "People", "households": "Households", "credits": "Credits"}


def reset():
    for key in ("messages", "prior", "pending"):
        st.session_state.pop(key, None)


def send(text):
    st.session_state.pending = text


def plot(df, group, metric, metrics, key):
    peak = df[metric].max()
    x = alt.X(f"{group}:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, labelPadding=9))
    y = alt.Y(f"{metric}:Q", title=LABELS[metric], axis=alt.Axis(format="~s", tickCount=5))
    base = alt.Chart(df).encode(x=x, y=y, tooltip=[group, *metrics])
    if group == "period" and len(df) > 1:
        fill = alt.Gradient(gradient="linear", x1=0, x2=0, y1=0, y2=1, stops=[
            alt.GradientStop(color="#87d8ca", offset=0), alt.GradientStop(color="#f7fbfb", offset=1)])
        chart = base.mark_area(color=fill, opacity=.62) + base.mark_line(
            color="#087c71", strokeWidth=3, point=alt.OverlayMarkDef(filled=True, size=56))
    else:
        chart = base.mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5).encode(
            color=alt.condition(alt.datum[metric] == int(peak), alt.value("#087c71"), alt.value("#6a99b7")))
    st.altair_chart(chart.properties(height=190).configure_view(stroke=None).configure_axis(
        domain=False, gridColor="#e0e9ed", labelColor="#42596e", ticks=False),
        use_container_width=True, key=key)


def answer(question):
    if question.casefold().strip(" !?.") in {"hi", "hello", "help", "selam", "merhaba"}:
        return {"text": "Hi! Try “Show monthly people for Atlas” and then “By region”."}
    try:
        planner = model_plan if cloud else local_plan
        plan = planner(question, st.session_state.get("prior"))
        rows, sql, args, steps, elapsed = execute(plan, dsn)
        if not rows:
            return {"text": "I found no matching groups. Try a different month or region."}
        df = pd.DataFrame(rows)
        if df[list(plan.metrics)].isna().any().any():
            return {"text": "I found conflicting grant records. Please check the demo ledger."}
        if plan.group == "period":
            df["period"] = pd.to_datetime(df["period"]).dt.strftime("%b")
        lead = "credits" if "credits" in plan.metrics else plan.metrics[0]
        facts = []
        if lead == "credits":
            facts.append(f"The grants total **{df[lead].sum():,} credits**.")
        for metric in plan.metrics:
            peak = df.loc[df[metric].idxmax()]
            if len(df) == 1:
                if metric != "credits":
                    facts.append(f"I counted **{peak[metric]:,} {metric}**.")
            elif metric == "credits":
                facts.append(f"**{peak[plan.group]}** had the largest allocation at {peak[metric]:,} credits.")
            else:
                facts.append(f"**{peak[plan.group]}** reached the most {metric} "
                             f"({peak[metric]:,}).")
        scope = " · ".join([plan.program or "All programs", plan.region or "All regions",
                            plan.month or "2025", "Groq" if cloud else "Local",
                            "PostgreSQL" if dsn else "SQLite"])
        st.session_state.prior = plan
        return dict(text=" ".join(facts), plan=plan, df=df, lead=lead, scope=scope,
                    sql=sql, args=args, steps=steps, elapsed=elapsed)
    except (ValueError, TypeError, KeyError, IndexError):
        return {"text": "I couldn't interpret that. Try one grouping, such as “Compare people by region in 2025”."}
    except Exception:
        return {"text": "I couldn't run this analysis. Check the optional connection settings and try again."}


def render(reply, index):
    st.markdown(reply["text"])
    if "plan" not in reply:
        return
    plan, df = reply["plan"], reply["df"]
    st.caption(reply["scope"])
    order = sorted(plan.metrics, key=lambda m: m != reply["lead"])
    tabs = st.tabs([LABELS[m] for m in order] + ["Table", "SQL & plan"])
    for tab, metric in zip(tabs, order):
        with tab:
            plot(df, plan.group, metric, plan.metrics, f"chart_{index}_{metric}")
    with tabs[-2]:
        table = df.rename(columns=LABELS)
        st.dataframe(table, hide_index=True, width="stretch", key=f"rows_{index}")
        st.download_button("Download CSV", table.to_csv(index=False), "synthetic-summary.csv",
                           "text/csv", key=f"csv_{index}", on_click="ignore")
    with tabs[-1]:
        st.code(reply["sql"], language="sql")
        st.write("Bound values", reply["args"])
        st.code("\n".join(reply["steps"]), language="text")
        st.caption(f"Query and row retrieval took {reply['elapsed']:.1f} ms.")


with st.container(key="banner"):
    st.markdown('<div class="tag">DECISION LAB &nbsp; / &nbsp; GRANT ANALYTICS</div>', unsafe_allow_html=True)
    title, clear = st.columns([5, 1])
    title.title("AI Decision Support Assistant")
    clear.button("New chat", on_click=reset, use_container_width=True)
    st.caption("Synthetic data  ·  Three programs across four regions  ·  January – December 2025")

cloud = configured and st.toggle("Use Groq for planning")
if cloud:
    st.caption("Your question and relevant prior plan will be sent to Groq. Use fictional data only.")

messages = st.session_state.setdefault("messages", [])
typed = st.chat_input("Ask about people, households or credits…", max_chars=300)
question = (typed or st.session_state.pop("pending", "")).strip()
with st.chat_message("assistant"):
    st.markdown("Hi! I can help you explore the 2025 grants. **What would you like to know?**")
    if not messages and not question:
        for i, example in enumerate(EXAMPLES):
            st.button(example, key=f"example_{i}", on_click=send, args=(example,))

for index, (prompt, reply) in enumerate(messages):
    with st.chat_message("user"):
        st.text(prompt)
    with st.chat_message("assistant"):
        render(reply, index)

if question:
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant"):
        with st.spinner("Checking the grant ledger…"):
            reply = answer(question)
        render(reply, len(messages))
    messages.append((question, reply))

prior = st.session_state.get("prior")
if prior:
    options = [label for group, label in (("region", "By region"), ("program", "By program"),
                                          ("period", "By month")) if prior.group != group]
    options += ["Add " + m for m in ("people", "households", "credits") if m not in prior.metrics]
    for column, label in zip(st.columns(len(options)), options):
        column.button(label, key="follow_" + label, on_click=send, args=(label,), use_container_width=True)
