import hashlib
import json
import os
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from logic import REQUIRED, load_csv, analyse, reorder_list, export_csv, money
from drafts import generate

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
st.set_page_config(page_title='Inventory Reorder Advisor', page_icon='📦', layout='wide')


def setting(name, default=''):
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except (FileNotFoundError, KeyError, ValueError):
        pass
    return os.getenv(name, default)


st.title('Inventory Reorder Advisor')
st.caption('AI-13 · Inventory planning and supplier purchase requests')
st.sidebar.header('Settings')
safety = st.sidebar.number_input('Safety stock days', min_value=0, max_value=60, value=7, step=1)
st.sidebar.caption('Stockout risk is based on lead time. Safety days increase the recommended order quantity.')
key = setting('GROQ_API_KEY').strip()
model = setting('GROQ_MODEL', 'openai/gpt-oss-120b').strip() or 'openai/gpt-oss-120b'
use_ai = st.sidebar.checkbox('Use Groq AI wording', value=bool(key))
st.sidebar.caption('AI configured' if key else 'No API key configured; local draft templates are available.')
source = st.radio('Inventory source', ['Sample inventory', 'Upload CSV'], horizontal=True)
sample = ROOT / 'data' / 'inventory.csv'
if sample.exists():
    st.download_button('Download sample CSV', sample.read_bytes(), 'inventory.csv', 'text/csv')
if source == 'Upload CSV':
    source_file = st.file_uploader('Upload inventory CSV', type=['csv'])
    if source_file is None:
        st.info('Required columns: ' + ', '.join(REQUIRED))
        st.stop()
else:
    source_file = sample
try:
    df = load_csv(source_file)
    data, errors = analyse(df, safety)
except ValueError as exc:
    st.error(str(exc))
    st.stop()
with st.expander('Inventory preview', expanded=False):
    st.dataframe(df, hide_index=True, use_container_width=True)
if not errors.empty:
    st.warning(f'{len(errors)} invalid record(s) excluded from calculations.')
    st.dataframe(errors, hide_index=True, use_container_width=True)
    st.download_button('Download validation errors', export_csv(errors), 'validation_errors.csv', 'text/csv')
if data.empty:
    st.error('No valid records remain. Correct the validation errors and try again.')
    st.stop()
items = reorder_list(data)
a,b,c,d = st.columns(4)
a.metric('Valid products', len(data))
b.metric('Reorder items', len(items))
c.metric('Critical items', int(items['urgency'].eq('Critical').sum()))
d.metric('Estimated cost', '₹' + money(sum(int(p) for p in items['reorder_cost_paise'])))
if items.empty:
    st.success('No valid item needs reordering under the current lead-time rule.')
    st.stop()
st.subheader('Reorder recommendations')
st.bar_chart(items['urgency'].value_counts().reindex(['Critical','High','Medium'], fill_value=0))
filter_value = st.selectbox('Filter urgency', ['All','Critical','High','Medium'])
filtered = items if filter_value == 'All' else items.loc[items['urgency'].eq(filter_value)]
view = filtered.drop(columns=['needs_reorder','supply_gap','reorder_cost_paise']).copy()
view['reorder_cost'] = filtered['reorder_cost_paise'].map(money)
colours = {'Critical':'#fecaca','High':'#fed7aa','Medium':'#fef08a'}
# Limit styling to the preview to avoid pandas Styler size limits on large files.
preview = view.head(1000)
if preview.empty:
    st.info('No items match this filter.')
else:
    st.dataframe(preview.style.apply(lambda row: [f'background-color: {colours[row["urgency"]]}; color: #111827'] * len(row), axis=1).format({'days_left':'{:.2f}','unit_cost':'{:,.2f}'}), hide_index=True, use_container_width=True)
if len(view) > len(preview):
    st.caption('Showing first 1,000 rows; exports include every matching row.')
st.download_button('Export full reorder list (CSV)', export_csv(items), 'reorder_list.csv', 'text/csv')
st.download_button('Export filtered list (CSV)', export_csv(filtered), 'filtered_reorder_list.csv', 'text/csv')
st.subheader('Supplier purchase requests')
st.caption('Drafts only. Review before sending; no emails are sent automatically.')
# Include dataset, model and AI setting in the cache identity; use one slot to avoid stale drafts.
identity = hashlib.sha256(items.to_csv(index=False).encode() + repr((safety,use_ai,model, bool(key))).encode()).hexdigest()
if st.session_state.get('draft_identity') != identity:
    st.session_state.pop('draft_result', None)
    st.session_state['draft_identity'] = identity
if st.button('Generate priority summary and emails', type='primary'):
    client = None
    if use_ai and key:
        try:
            from groq import Groq
            client = Groq(api_key=key, timeout=15.0, max_retries=0)
        except Exception:
            st.warning('Could not initialize Groq. Local templates will be used.')
    with st.spinner('Preparing supplier drafts…'):
        st.session_state['draft_result'] = generate(items, client, model)
result = st.session_state.get('draft_result')
if result:
    if result['ai_calls']:
        st.info(f'{result["ai_calls"]} wording request(s) validated from Groq; all inventory figures calculated by Python.')
    else:
        st.info('Local template mode: no validated Groq response was used.')
    for warning in result['warnings']:
        st.warning(warning)
    st.markdown('**Priority summary**')
    st.text(result['summary'])
    for i,email in enumerate(result['emails']):
        with st.expander(email['subject']):
            st.text(email['body'])
            st.json(email, expanded=False)
    st.download_button('Export supplier drafts (JSON)', json.dumps(result['emails'], ensure_ascii=False, indent=2), 'supplier_drafts.json', 'application/json')
