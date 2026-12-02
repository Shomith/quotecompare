# QuoteCompare

**Compare vendor quotes for an interior project in two minutes, not an afternoon.**

Upload 2–5 vendor quotations as PDFs. QuoteCompare lines them up item by item and shows the real cheapest option once missing items are priced in. It also flags overpriced and suspiciously cheap lines and checks the arithmetic. Finally, it writes a clarification message for each vendor that you can paste into WhatsApp or email.

![QuoteCompare](docs/screenshot.png)

---

## The problem

On a typical home-interiors job, a designer collects quotes from several vendors for the kitchen, wardrobes, false ceiling and so on. Every vendor uses its own format, names items differently and quietly leaves things out ("installation extra", no wardrobe loft). Designers compare these by hand in Excel. That takes time and invites mistakes, and it often goes to the vendor that only *looks* cheapest. The homeowner then sees the gap later as a cost overrun.

**Who it's for**

| User | What they need |
|---|---|
| Interior designer | A fair, like-for-like comparison fast, and a list of what to ask each vendor |
| Homeowner | Confidence that the chosen quote has no hidden extras |
| Vendor | Clear, specific questions instead of a vague "reduce your price" |

## What it does

1. **Reads any quote format.** An LLM (Google Gemini by default, or Anthropic Claude) reads each PDF (tables, scans, odd layouts) and returns structured line items, taxes and terms. It maps every item to a common list such as "Kitchen base cabinets" or "Wardrobe loft", so "Kitchen lower units" and "Base cabinets – kitchen" count as the same thing.
2. **Finds gaps.** If one vendor priced an item and another didn't, the missing item is flagged and priced at the median of the other vendors.
3. **Shows a like-for-like total.** Each quote's total plus the cost of its gaps. In the sample data, the cheapest quote as written (₹5.0 L) is the most expensive like for like (₹6.2 L).
4. **Flags price outliers.** It compares rates per unit (₹/sqft, ₹/rft) when units match and line amounts otherwise. Lines more than 25% above the other vendors are flagged high. Lines more than 30% below are flagged too, because a low price often means a cheaper spec (for example, MR ply instead of BWP).
5. **Checks the maths.** Qty × rate vs amount, line sum vs subtotal, the GST %, and the grand total.
6. **Checks missing terms.** No warranty, timeline or payment terms means a flag.
7. **Writes clarification messages.** One message per vendor, built from that vendor's flags.
8. **Keeps a human in the loop.** The designer can correct anything the AI misread in the *Extracted data* tab, and the comparison updates live.
9. **Exports to Excel.** Summary, side-by-side grid, specs and flags.

## Product decisions

- **The LLM extracts; plain code decides.** The model only turns PDFs into structured data, constrained to a fixed JSON schema. All comparisons, thresholds and maths checks are deterministic Python. A designer can trust a number only if they can trace it, and the same inputs always give the same flags.
- **A "like-for-like total", not just a "cheapest" label.** The main risk in the comparison is the vendor that left things out, so that is the number shown first.
- **Low prices are flagged as well as high ones.** In interiors, "cheap" often means a different material. The flag shows the spec so the designer can check it.
- **Every flag ends in an action.** The output is a message to send, not just a red cell.
- **Demo mode needs no API key**, so anyone can try it in 10 seconds.

## How I'd measure success

| Metric | Why |
|---|---|
| Time from receiving quotes to vendor shortlist | Main value: minutes instead of hours |
| % of extracted lines the designer edits | Extraction accuracy (lower is better) |
| Hidden cost surfaced per project (₹) | Money protected for homeowners |
| Share of projects where the like-for-like pick ≠ the as-quoted pick | How often the tool changes the decision |
| Post-award cost overrun vs baseline | The outcome homeowners feel |

## What I'd build next

- Compare quote revisions from the same vendor (what changed between v1 and v2?)
- Learn fair-price ranges per city and spec from past quotes, so a single quote can be benchmarked
- Send clarification messages over WhatsApp and parse the replies back in
- Handle Excel and image quotes as well as PDFs

---

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

The sample quotes work without a key. To upload your own PDFs, pick a provider in the sidebar and enter a key:

- **Google Gemini (default, free tier):** get a key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey), or set `GEMINI_API_KEY`.
- **Anthropic Claude:** set `ANTHROPIC_API_KEY`.

The model can be changed in the sidebar or with `GEMINI_MODEL` / `CLAUDE_MODEL`.

```bash
pytest                         # tests for matching, flags, maths checks and both LLM calls
python scripts/make_samples.py # regenerate the sample PDFs
```

### Project layout

```
app.py                    Streamlit UI
quotecompare/extract.py   PDF → structured quote (Gemini or Claude, JSON schema)
quotecompare/taxonomy.py  Common item names for home-interior quotes
quotecompare/compare.py   Matching, gaps, outliers, maths checks, like-for-like totals
quotecompare/report.py    Vendor messages and Excel export
samples/                  Three sample quotes (PDF) and their extracted JSON
tests/                    pytest
```

**Stack:** Python, Streamlit, Google Gemini API and Anthropic Claude API (PDF input + structured output), pandas, rapidfuzz, openpyxl, pytest. Built with Claude Code.
