"""Outputs a designer can act on: vendor clarification messages and an Excel workbook."""

from __future__ import annotations

import io

import pandas as pd

from .compare import Comparison


def vendor_questions(comp: Comparison) -> dict[str, str]:
    """One ready-to-send clarification message per vendor, built from that vendor's flags."""
    messages: dict[str, str] = {}
    for v in comp.vendors:
        flags = [f for f in comp.flags if f.vendor == v]
        if not flags:
            continue
        lines = []
        for f in flags:
            if f.kind == "missing_item":
                lines.append(f"{f.item}: this is not in your quote. Is it excluded, or included under another line? "
                             f"If excluded, please share a price.")
            elif f.kind == "price_high":
                lines.append(f"{f.item}: your rate is noticeably higher than other quotes for the same scope. "
                             f"Could you confirm the spec and whether there is room on the price?")
            elif f.kind == "price_low":
                lines.append(f"{f.item}: please confirm the exact material and brand for this line, "
                             f"so we can compare like for like.")
            elif f.kind == "math_error":
                lines.append(f"{f.item}: the figures do not add up ({f.message}). Please send a corrected quote.")
            elif f.kind == "missing_term":
                lines.append(f"{f.item}: please state this in the quote.")
        body = "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))
        messages[v] = (f"Hi {v} team,\n\nThanks for the quotation. Before we finalise, could you help with a few points?\n\n"
                       f"{body}\n\nThanks,\n")
    return messages


def to_excel(comp: Comparison) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        comp.summary.to_excel(xw, sheet_name="Summary", index=False)
        comp.amounts.rename_axis("Item").to_excel(xw, sheet_name="Side by side (pre-tax)")
        comp.specs.rename_axis("Item").to_excel(xw, sheet_name="Specs")
        comp.flags_frame().to_excel(xw, sheet_name="Flags", index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(12, width + 2), 70)
    return buf.getvalue()
