# Inventory Reorder Advisor — AI-13

A Streamlit + Pandas + Groq project for detecting stockout risk, calculating reorder quantities and drafting purchase requests by supplier. This is a self-contained replacement for the repository layout that had `app.py` at root but its dependencies inside a ZIP.

## Local setup (Windows / VS Code)

1. Extract the ZIP. Open the extracted folder containing `app.py` in VS Code.
2. Use Python 3.11 or 3.12. In Terminal > New Terminal, run:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The terminal prints a local URL (normally http://localhost:8501). Sample inventory is selected by default. Choose **Upload CSV** to analyze your own synthetic inventory. Click **Generate priority summary and emails**. Template mode works without an API key; it is explicitly labeled, not claimed as AI output.

## Streamlit Community Cloud deployment

1. Extract the ZIP and upload the **contents** of the extracted folder to the root of your existing GitHub repository on the `main` branch, replacing `app.py`, `README.md` and any matching files. Upload the directories `data/`, `prompts/`, `.streamlit/` and all individual Python files and `requirements.txt`. Do not upload only the ZIP. The old ZIP and unrelated files are not required for Streamlit.
2. On Streamlit Community Cloud, open the existing app's management screen and confirm repository `ltejeshreddy-dev/Inventory-Reorder-Advisor`, branch `main`, and main file path `app.py`. Reboot the app after committing the files. If you create a new app, use the same values.
3. In app Settings > Secrets, configure your authorized Groq credentials (if eligible):

```toml
GROQ_API_KEY = "YOUR_OWN_KEY"
GROQ_MODEL = "openai/gpt-oss-120b"
```

Never commit the key. For local use, copy `.env.example` to `.env`, set your own key and restart Streamlit. Groq is called only when enabled and a key is configured. API failures use a local template and display a warning. The model can be changed in Secrets or `.env` if availability changes.

Existing deployment URL (not independently verified during this repair): https://inventory-reorder-advisor-n3kmbtusaoeyskllrvdbsu.streamlit.app/

## Dataset and calculations

`data/inventory.csv` contains 80 newly generated, deterministic synthetic records; no real or confidential information. Includes one negative-stock row and one zero-sales row. The seven required columns are `sku`, `product_name`, `supplier`, `stock_on_hand`, `avg_daily_sales`, `lead_time_days`, `unit_cost` (INR). The original archived dataset was not accessible, so this is a replacement sample, not an exact copy.

- Pandas computes days left = stock / average daily sales; zero sales means infinite days left and no reorder.
- Flag only when days left is strictly less than supplier lead time and sales are positive.
- Order quantity = ceiling(max(0, daily sales × (lead time + safety days) − stock)), for flagged items only. Safety defaults to seven days and can be changed to 0–60.
- Critical: days left < one third of lead time; High: < two thirds; Medium: all other flagged items. Sort by urgency and descending supply gap, then SKU.
- Calculate cost using exact integer paise; the same quantity and monetary total are inserted in every draft. The CSV displays exact monetary values.
- Reject invalid values, malformed files, empty files, duplicate SKU (case-insensitive), fractional stock or lead time, and costs with more than two decimals. Numeric fields are limited to 100 million; input is limited to 10 MB and 10,000 rows. SKU and text are preserved as text. Spreadsheet exports escape formula-like user text.

## AI workflow and prompt change

`prompts/email.txt` and `prompts/summary.txt` ask Groq to select approved professional wording using JSON. The model receives urgency metadata only (no names, quantities, costs or full CSV). Python validates the exact keys and enumerated wording values, inserts computed data, and groups flagged rows by supplier. Each email is a JSON object with supplier, subject and body. No email is sent automatically. The priority summary identifies actual urgent items using deterministic calculations.

Compared with the original free-form JSON approach, this version restricts AI output to approved wording choices, preventing invented quantities and supplier names. A mocked response containing an invented quantity is rejected; the corrected mock response is accepted on retry. This is a validation/retry improvement, not proof that a live model obeys the new prompt more often. Live prompt comparison remains to be performed with an authorized API key.

## Testing

```powershell
python tests.py
```

26 automated tests cover the formulas, validation, CSV export, exact costs, supplier isolation, sample data and mocked AI responses. See `test-log.md`. Streamlit UI and live Groq integration were not executed in the repair environment because the packages/network credentials were unavailable. A Streamlit smoke test (`smoke_test.py`) and GitHub Actions workflow are included for a local or CI run after installation. Run `python smoke_test.py` and test the live Groq integration before submission. The ZIP does not update GitHub or the deployed app automatically.

## Responsible AI

Use synthetic/non-confidential CSV data. All purchase requests are drafts. Verify quantities, unit prices, supplier names and totals before using them. No AI-generated inventory figures are trusted, no credentials are stored in source code, and the model receives only urgency metadata.

## Project layout

```text
app.py                  Streamlit UI
logic.py                CSV validation, calculations and export
drafts.py               Optional Groq calls and supplier drafts
requirements.txt        Dependencies
data/inventory.csv      80-row synthetic sample
prompts/email.txt       Supplier wording prompt
prompts/summary.txt     Summary wording prompt
.env.example            Credential template (no secrets)
.streamlit/config.toml  Streamlit configuration
tests.py                26 automated tests
smoke_test.py           Streamlit UI smoke test
.github/workflows/test.yml  CI verification
test-log.md             Actual test results
README.md               Setup and deployment
```
