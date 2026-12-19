# Inventory Reorder Advisor (AI-13)

**Problem:** find items that will run out before the supplier can deliver, and draft one purchase request per supplier.
**Dataset:** `data/inventory.csv`, 80 synthetic rows, including one zero-sales item and one negative-stock error.

## Run
    pip install -r requirements.txt
    cp .env.example .env    # add your Groq key
    streamlit run app.py
    python tests.py

## Reorder logic (pandas)
- days_left = stock_on_hand / avg_daily_sales (infinite when sales are zero)
- Flag when days_left < lead_time_days
- reorder_qty = ceil(avg_daily_sales × (lead_time_days + safety_days) − stock_on_hand); safety_days defaults to 7 (an assumption, adjustable)
- Urgency: Critical if days_left is under 1/3 of lead time, High if under 2/3, otherwise Medium
- Rows with blank, non-numeric, negative or duplicate-SKU values are excluded and shown

## AI workflow
Model: `openai/gpt-oss-120b` on Groq (change with `GROQ_MODEL`). Prompts are in `prompts/`.
- Email: only the supplier name and an urgent flag are sent. The AI writes wording with an `{{ITEMS}}` placeholder; Python inserts items, quantities and costs.
- Summary: only the top five product names, rank, urgency and out-of-stock flag are sent.
- AI output is rejected if it is not valid JSON, contains its own numbers, or names the wrong supplier. Emails are retried once.

## Test results
See `test-log.md`. Logic tests are recorded there; live AI tests are still to be run.

## Improvement and re-test
To be completed after live testing.

## Responsible AI
Emails are drafts for human review. Each email is built from one supplier's rows. Use no real or confidential data.

## Live app
To be added after deployment.

## Deploy on Streamlit Community Cloud
1. Push this folder to GitHub (never commit `.env` or `.streamlit/secrets.toml`).
2. At share.streamlit.io choose New app, select the repo, branch and `app.py`.
3. Under Advanced settings, Secrets, paste: `GROQ_API_KEY = "your_key"`.
4. Deploy, upload `data/inventory.csv`, and paste the app link into the section above.
