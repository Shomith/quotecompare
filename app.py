"""QuoteCompare: compare vendor quotes for an interior project in a couple of minutes.

Run:  streamlit run app.py
"""

from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import streamlit as st

from quotecompare.compare import compare_quotes
from quotecompare.extract import DEFAULT_CLAUDE_MODEL, DEFAULT_GEMINI_MODEL, extract_quote
from quotecompare.report import to_excel, vendor_questions

SAMPLES = Path(__file__).parent / "samples"
SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "⚪"}
KIND_LABEL = {
    "missing_item": "Missing item",
    "price_high": "Priced high",
    "price_low": "Priced low",
    "math_error": "Maths error",
    "missing_term": "Missing term",
}

st.set_page_config(page_title="QuoteCompare", page_icon="🧾", layout="wide")


def inr(x: float | None) -> str:
    if x is None or pd.isna(x):
        return "—"
    x = round(float(x))
    s = str(abs(x))
    if len(s) > 3:  # Indian digit grouping: 12,34,567
        head, tail = s[:-3], s[-3:]
        head = ",".join([head[max(i - 2, 0):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'-' if x < 0 else ''}₹{s}"


@st.cache_data(show_spinner=False)
def _extract_cached(digest: str, pdf_bytes: bytes, name: str, provider: str, model: str, _api_key: str) -> dict:
    return extract_quote(pdf_bytes, name, provider=provider, api_key=_api_key, model=model)


def load_samples() -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((SAMPLES / "extracted").glob("*.json"))]


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Quotes")
    mode = st.radio("Source", ["Sample quotes (no API key needed)", "Upload my quotes"], index=0)
    api_key = ""
    files = []
    if mode == "Upload my quotes":
        provider_label = st.selectbox("AI model provider", ["Google Gemini (free tier)", "Anthropic Claude"])
        provider = "gemini" if provider_label.startswith("Google") else "claude"
        env_name = "GEMINI_API_KEY" if provider == "gemini" else "ANTHROPIC_API_KEY"
        default_key = os.environ.get(env_name, "")
        try:
            default_key = default_key or st.secrets.get(env_name, "")
        except Exception:
            pass
        key_help = ("Free key from aistudio.google.com/apikey. " if provider == "gemini" else "") + \
                   "Used only to read your PDFs. Not stored."
        api_key = st.text_input(f"{provider_label.split(' (')[0]} API key", value=default_key, type="password",
                                help=key_help)
        model = st.text_input("Model", value=DEFAULT_GEMINI_MODEL if provider == "gemini" else DEFAULT_CLAUDE_MODEL,
                              help="Change this if the provider retires the model.")
        files = st.file_uploader("Vendor quotes (PDF, 2–5 files)", type="pdf", accept_multiple_files=True)
    else:
        st.caption("Three quotes for a 2BHK job in Bengaluru: kitchen, two wardrobes, TV unit and false ceiling.")
        for p in sorted((SAMPLES / "pdfs").glob("*.pdf")):
            st.download_button(f"⬇ {p.stem.replace('_', ' ').title()}", p.read_bytes(), p.name, "application/pdf",
                               width="stretch")
    st.divider()
    st.caption("An LLM (Gemini or Claude) reads the PDFs. The matching, maths checks and outlier rules are plain Python, "
               "so every flag can be traced back to the quote.")

st.title("🧾 QuoteCompare")
st.markdown("Upload vendor quotes for one interior project. See the **real** cheapest option, "
            "what each vendor left out, and what to ask them before you award the order.")

# ---------------------------------------------------------------- get structured quotes
if mode == "Upload my quotes":
    if len(files) < 2:
        st.info("Upload at least two PDF quotes in the sidebar to start. Or switch to the sample quotes to see how it works.")
        st.stop()
    if not api_key:
        st.warning("Add an API key in the sidebar so the AI can read the PDFs. Gemini keys are free at aistudio.google.com/apikey.")
        st.stop()
    blobs = [(f.name, f.getvalue()) for f in files]
    with st.spinner(f"Reading {len(blobs)} quotes with {provider_label.split(' (')[0]}…"):
        try:
            with ThreadPoolExecutor(max_workers=5) as pool:
                quotes = list(pool.map(
                    lambda b: _extract_cached(hashlib.sha256(b[1]).hexdigest(), b[1], b[0], provider, model, api_key),
                    blobs))
        except Exception as e:  # show the problem instead of a stack trace
            st.error(f"Could not read the quotes: {e}")
            st.stop()
    source_id = "|".join(hashlib.sha256(b).hexdigest()[:12] for _, b in blobs)
else:
    quotes = load_samples()
    source_id = "samples"

# Keep a working copy the designer can correct (human in the loop).
if st.session_state.get("source_id") != source_id:
    st.session_state.source_id = source_id
    st.session_state.quotes = [json.loads(json.dumps(q)) for q in quotes]
quotes = [json.loads(json.dumps(q)) for q in st.session_state.quotes]

try:
    comp = compare_quotes(quotes)
except ValueError as e:
    st.error(str(e))
    st.stop()

summary = comp.summary.set_index("Vendor")
cheapest_quoted = summary["Quoted total (incl. GST)"].idxmin()
cheapest_real = summary["Like-for-like total (incl. GST)"].idxmin()

# ---------------------------------------------------------------- headline
if cheapest_quoted != cheapest_real:
    st.warning(
        f"**{cheapest_quoted}** looks cheapest at {inr(summary.loc[cheapest_quoted, 'Quoted total (incl. GST)'])}, "
        f"but it leaves out {int(summary.loc[cheapest_quoted, 'Items missing'])} item(s) worth about "
        f"{inr(summary.loc[cheapest_quoted, 'Like-for-like total (incl. GST)'] - summary.loc[cheapest_quoted, 'Quoted total (incl. GST)'])} incl. GST. "
        f"Comparing like for like, **{cheapest_real}** is cheapest at "
        f"{inr(summary.loc[cheapest_real, 'Like-for-like total (incl. GST)'])}.", icon="⚠️")
else:
    st.success(f"**{cheapest_real}** is cheapest both as quoted and like for like.", icon="✅")

cols = st.columns(len(comp.vendors))
for col, v in zip(cols, comp.vendors):
    row = summary.loc[v]
    with col, st.container(border=True):
        st.markdown(f"**{v}**")
        st.metric("Like-for-like total", inr(row["Like-for-like total (incl. GST)"]),
                  delta=(f"+{inr(row['Like-for-like total (incl. GST)'] - row['Quoted total (incl. GST)'])} hidden in gaps"
                         if row["Cost of missing items"] else None),
                  delta_color="inverse" if row["Cost of missing items"] else "off")
        st.caption(f"As quoted: {inr(row['Quoted total (incl. GST)'])} · "
                   f"{int(row['Items missing'])} missing · {int(row['High-severity flags'])} high flags")

flags_df = comp.flags_frame()
tab_flags, tab_grid, tab_msgs, tab_data = st.tabs(
    [f"Flags ({len(flags_df)})", "Side by side", "Questions for vendors", "Extracted data (editable)"])

# ---------------------------------------------------------------- flags
with tab_flags:
    c1, c2 = st.columns(2)
    pick_v = c1.multiselect("Vendor", comp.vendors, default=comp.vendors)
    pick_s = c2.multiselect("Severity", ["high", "medium", "low"], default=["high", "medium"])
    view = flags_df[flags_df.vendor.isin(pick_v) & flags_df.severity.isin(pick_s)]
    if view.empty:
        st.write("Nothing to flag with these filters.")
    for _, f in view.iterrows():
        impact = f" · impact ≈ {inr(f.impact_inr)}" if f.impact_inr else ""
        st.markdown(f"{SEVERITY_ICON[f.severity]} **{f.vendor}** · {KIND_LABEL[f.kind]} · *{f['item']}*{impact}  \n"
                    f"<span style='color:gray'>{f.message}</span>", unsafe_allow_html=True)

# ---------------------------------------------------------------- side-by-side grid
with tab_grid:
    st.caption("Pre-tax line amounts. Green marks the lowest price for each item; red cells are items the vendor did not quote.")
    grid = comp.amounts.copy()
    totals = pd.DataFrame([grid.sum()], index=["Total of lines (pre-tax)"])
    shown = pd.concat([grid, totals])

    def _style(row):
        if row.name == "Total of lines (pre-tax)":
            return ["font-weight: bold"] * len(row)
        low = row.min()
        return ["background-color: #fde2e1" if pd.isna(x)
                else "background-color: #dff3e3" if x == low and row.notna().sum() > 1 else "" for x in row]

    st.dataframe(shown.style.apply(_style, axis=1).format(inr, na_rep="Missing"),
                 width="stretch", height=min(60 + 36 * len(shown), 700))
    with st.expander("Material / spec per vendor"):
        st.dataframe(comp.specs.fillna("Missing"), width="stretch")
    with st.expander("Commercial terms"):
        st.dataframe(summary[["Warranty", "Timeline"]], width="stretch")

# ---------------------------------------------------------------- vendor messages
with tab_msgs:
    st.caption("A clarification message for each vendor, built from their flags. Copy it into WhatsApp or email.")
    for v, msg in vendor_questions(comp).items():
        with st.expander(v, expanded=False):
            st.code(msg, language=None, wrap_lines=True)

# ---------------------------------------------------------------- editable extraction
with tab_data:
    st.caption("Check what the AI read from each PDF. Fix anything it got wrong and the comparison updates.")
    for i, q in enumerate(st.session_state.quotes):
        with st.expander(f"{q['vendor_name']} · {q.get('source_file', '')}"):
            df = pd.DataFrame(q["line_items"])[["description", "item_key", "material_spec",
                                                  "quantity", "unit", "unit_price", "amount"]]
            edited = st.data_editor(df, key=f"edit_{source_id}_{i}", num_rows="dynamic", width="stretch")
            if not edited.equals(df):
                st.session_state.quotes[i]["line_items"] = json.loads(edited.to_json(orient="records"))
                st.rerun()

st.divider()
st.download_button("⬇ Download comparison (Excel)", to_excel(comp), "quote_comparison.xlsx",
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
