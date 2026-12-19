import json, os
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from groq import Groq, GroqError
import logic

load_dotenv()
PROMPTS = Path(__file__).parent / "prompts"
COLOURS = {"Critical": "#f8b4b4", "High": "#fcd29f", "Medium": "#fdf0a6"}


def setting(name, default=None):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except FileNotFoundError:
        pass
    return os.getenv(name, default)


def ask(client, prompt_file, payload):
    res = client.chat.completions.create(
        model=setting("GROQ_MODEL", "openai/gpt-oss-120b"),
        messages=[{"role": "system", "content": (PROMPTS / prompt_file).read_text()},
                  {"role": "user", "content": json.dumps(payload)}],
        response_format={"type": "json_object"},
        temperature=0.2)
    return res.choices[0].message.content


def generate(client, items):
    emails, problems, summary = [], [], None
    top = items.head(5)
    try:
        payload = [{"rank": chr(65 + i), "product": r.product_name, "urgency": r.urgency,
                    "out_of_stock": bool(r.stock_on_hand == 0)} for i, r in enumerate(top.itertuples())]
        summary = logic.parse_json(ask(client, "summary.txt", payload)).get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError("The AI returned an empty summary.")
        logic.check_wording(summary, top["product_name"])
    except (GroqError, ValueError) as e:
        summary = None
        problems.append(f"Priority summary: {e}")
    suppliers = items["supplier"].unique()
    for supplier in suppliers:
        rows = items[items["supplier"] == supplier]
        urgent = bool((rows["urgency"] == "Critical").any())
        for attempt in range(2):
            try:
                raw = ask(client, "email.txt", {"supplier": supplier, "urgent": urgent})
                emails.append(logic.build_email(raw, supplier, rows, suppliers))
                break
            except (GroqError, ValueError) as e:
                if attempt == 1:
                    problems.append(f"{supplier}: {e}")
    return summary, emails, problems


st.set_page_config(page_title="Inventory Reorder Advisor", layout="wide")
st.title("Inventory Reorder Advisor")
file = st.file_uploader("Upload inventory.csv", type="csv")
safety = st.sidebar.number_input("Safety stock (days beyond lead time)", 0, 60, 7)
if not file:
    st.info("Upload a CSV with these columns: " + ", ".join(logic.REQUIRED))
    st.stop()
try:
    df = logic.load_csv(file)
except ValueError as e:
    st.error(str(e))
    st.stop()

st.subheader("Uploaded data")
st.dataframe(df, hide_index=True)
data, errors = logic.analyse(df, safety)
if not errors.empty:
    st.warning(f"{len(errors)} row(s) have data errors and are excluded. Fix them and upload again.")
    st.dataframe(errors, hide_index=True)
items = logic.reorder_list(data)
if items.empty:
    st.success("No valid item needs reordering.")
    st.stop()

a, b, c = st.columns(3)
a.metric("Items to reorder", len(items))
b.metric("Suppliers", items["supplier"].nunique())
c.metric("Total order value (INR)", f"{items['reorder_cost'].sum():,.2f}")
view = items.drop(columns="needs_reorder")
st.subheader("Reorder list")
st.dataframe(view.style.apply(
    lambda r: [f"background-color: {COLOURS[r['urgency']]}; color: black"] * len(r), axis=1)
    .format({"days_left": "{:.1f}", "unit_cost": "{:,.2f}", "reorder_cost": "{:,.2f}",
             "avg_daily_sales": "{:g}", "stock_on_hand": "{:g}", "lead_time_days": "{:g}"}),
    hide_index=True)
st.download_button("Download reorder list (CSV)", view.to_csv(index=False), "reorder_list.csv", "text/csv")

# Drafts are tied to the figures they were built from, so stale ones never show.
run_id = str(hash(view.to_csv(index=False)))
if st.button("Draft summary and emails", type="primary"):
    key = setting("GROQ_API_KEY")
    if not key:
        st.error("GROQ_API_KEY is not set. Add it to Streamlit Secrets or .env.")
    else:
        with st.spinner("Drafting..."):
            st.session_state[run_id] = generate(Groq(api_key=key), items)

if run_id in st.session_state:
    summary, emails, problems = st.session_state[run_id]
    for p in problems:
        st.error(p)
    if summary:
        st.subheader("Priority summary")
        st.write(summary)
        st.dataframe(items.head(5)[["product_name", "urgency", "days_left", "lead_time_days", "reorder_qty"]],
                     hide_index=True)
    if emails:
        st.subheader("Draft emails")
        st.caption("These are drafts. Review each one before sending.")
        for e in emails:
            with st.expander(f"{e['supplier']}: {e['subject']}"):
                st.text_area("Body", e["body"], height=320, key=run_id + e["supplier"])
                st.json(e, expanded=False)
        st.download_button("Download emails (JSON)", json.dumps(emails, indent=2), "emails.json")
