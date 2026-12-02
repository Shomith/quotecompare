"""Compare structured vendor quotes: line up items, find gaps, outliers and maths errors.

Everything here is deterministic Python, so the same quotes always give the same
flags and a designer can trace every number back to the PDF.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median

import pandas as pd
from rapidfuzz import fuzz

from .taxonomy import label_for

# Thresholds, kept in one place so they are easy to tune and to explain.
OUTLIER_HIGH = 1.25        # 25% above the median rate of the other vendors
OUTLIER_LOW = 0.70         # 30% below: often a sign of a cheaper spec
MATH_TOLERANCE = 0.01      # 1% slack for rounding
FUZZY_MATCH_SCORE = 85     # for "other:" items that are not in the taxonomy
HIGH_IMPACT_SHARE = 0.05   # a missing item worth >5% of a typical quote is high severity


@dataclass
class Flag:
    severity: str          # "high" | "medium" | "low"
    kind: str              # "missing_item" | "price_high" | "price_low" | "math_error" | "missing_term"
    vendor: str
    item: str
    message: str
    impact_inr: float = 0.0


@dataclass
class Comparison:
    vendors: list[str]
    amounts: pd.DataFrame          # rows = item label, cols = vendor, values = line amount (pre-tax)
    specs: pd.DataFrame            # same shape, material spec text
    summary: pd.DataFrame          # one row per vendor
    flags: list[Flag] = field(default_factory=list)

    def flags_frame(self) -> pd.DataFrame:
        order = {"high": 0, "medium": 1, "low": 2}
        rows = [f.__dict__ for f in self.flags]
        df = pd.DataFrame(rows, columns=["severity", "kind", "vendor", "item", "message", "impact_inr"])
        if df.empty:
            return df
        return df.sort_values(by=["severity", "impact_inr"], key=lambda s: s.map(order) if s.name == "severity" else -s)


def _num(x) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _unify_other_keys(quotes: list[dict]) -> None:
    """Give fuzzy-equal 'other:' items from different vendors the same key (in place)."""
    canonical: list[str] = []
    for q in quotes:
        for li in q["line_items"]:
            key = li.get("item_key") or ""
            if not key.startswith("other:"):
                continue
            name = key[len("other:"):]
            match = next((c for c in canonical if fuzz.token_set_ratio(name, c) >= FUZZY_MATCH_SCORE), None)
            if match is None:
                canonical.append(name)
                match = name
            li["item_key"] = f"other:{match}"


def _merge_duplicate_lines(quote: dict) -> dict[str, dict]:
    """A vendor may split one item over several lines; sum them per item key."""
    merged: dict[str, dict] = {}
    for li in quote["line_items"]:
        key = li.get("item_key") or f"other:{li.get('description', 'item')}"
        amount = _num(li.get("amount")) or 0.0
        if key in merged:
            m = merged[key]
            m["amount"] += amount
            m["quantity"] = None if m["unit"] != li.get("unit") else (m["quantity"] or 0) + (_num(li.get("quantity")) or 0)
            if li.get("material_spec") and li["material_spec"] not in m["spec"]:
                m["spec"] = "; ".join(filter(None, [m["spec"], li["material_spec"]]))
            m["lines"].append(li)
        else:
            merged[key] = {
                "amount": amount,
                "quantity": _num(li.get("quantity")),
                "unit": (li.get("unit") or "").strip().lower() or None,
                "spec": li.get("material_spec") or "",
                "lines": [li],
            }
    for m in merged.values():
        q = m["quantity"]
        m["rate"] = m["amount"] / q if q and m["unit"] not in (None, "lumpsum", "ls", "lot") else None
    return merged


def _math_flags(quote: dict) -> list[Flag]:
    vendor = quote["vendor_name"]
    flags: list[Flag] = []
    for li in quote["line_items"]:
        q, r, a = _num(li.get("quantity")), _num(li.get("unit_price")), _num(li.get("amount"))
        if q and r and a and abs(q * r - a) > max(1.0, MATH_TOLERANCE * a):
            flags.append(Flag("high", "math_error", vendor, li["description"],
                              f"{q:g} × ₹{r:,.0f} = ₹{q * r:,.0f}, but the quote says ₹{a:,.0f}",
                              impact_inr=abs(a - q * r)))

    line_sum = sum(_num(li.get("amount")) or 0 for li in quote["line_items"])
    subtotal = _num(quote.get("subtotal"))
    if subtotal and abs(line_sum - subtotal) > max(1.0, MATH_TOLERANCE * subtotal):
        flags.append(Flag("high", "math_error", vendor, "Subtotal",
                          f"Line items add up to ₹{line_sum:,.0f}, but the subtotal says ₹{subtotal:,.0f}",
                          impact_inr=abs(subtotal - line_sum)))

    base = (subtotal or line_sum) - (_num(quote.get("discount")) or 0)
    gst_pct, gst_amt = _num(quote.get("gst_percent")), _num(quote.get("gst_amount"))
    if gst_pct and gst_amt and abs(base * gst_pct / 100 - gst_amt) > max(1.0, MATH_TOLERANCE * gst_amt):
        flags.append(Flag("medium", "math_error", vendor, "GST",
                          f"{gst_pct:g}% of ₹{base:,.0f} is ₹{base * gst_pct / 100:,.0f}, but GST is shown as ₹{gst_amt:,.0f}",
                          impact_inr=abs(gst_amt - base * gst_pct / 100)))
    total = _num(quote.get("grand_total"))
    if total and gst_amt is not None and abs(base + gst_amt - total) > max(1.0, MATH_TOLERANCE * total):
        flags.append(Flag("high", "math_error", vendor, "Grand total",
                          f"Subtotal − discount + GST = ₹{base + gst_amt:,.0f}, but the grand total says ₹{total:,.0f}",
                          impact_inr=abs(total - base - gst_amt)))
    return flags


def compare_quotes(quotes: list[dict]) -> Comparison:
    if len(quotes) < 2:
        raise ValueError("Need at least two quotes to compare")

    # Make vendor names unique, in case two files come from the same vendor.
    seen: dict[str, int] = {}
    for q in quotes:
        name = (q.get("vendor_name") or q.get("source_file") or "Vendor").strip()
        seen[name] = seen.get(name, 0) + 1
        q["vendor_name"] = name if seen[name] == 1 else f"{name} ({seen[name]})"

    _unify_other_keys(quotes)
    vendors = [q["vendor_name"] for q in quotes]
    merged = {q["vendor_name"]: _merge_duplicate_lines(q) for q in quotes}
    all_keys = sorted({k for m in merged.values() for k in m}, key=lambda k: (k.startswith("other:"), k))

    amounts = pd.DataFrame(index=[label_for(k) for k in all_keys], columns=vendors, dtype="float")
    specs = pd.DataFrame(index=amounts.index, columns=vendors, dtype="object")
    for v in vendors:
        for k in all_keys:
            if k in merged[v]:
                amounts.loc[label_for(k), v] = merged[v][k]["amount"]
                specs.loc[label_for(k), v] = merged[v][k]["spec"] or "—"

    line_totals = {v: sum(m["amount"] for m in merged[v].values()) for v in vendors}
    typical_total = median(line_totals.values())
    flags: list[Flag] = []
    gap_cost = {v: 0.0 for v in vendors}

    for k in all_keys:
        label = label_for(k)
        present = [v for v in vendors if k in merged[v]]
        missing = [v for v in vendors if k not in merged[v]]
        med_amount = median(merged[v][k]["amount"] for v in present)

        # 1. Gaps: someone else quoted this, this vendor did not.
        for v in missing:
            gap_cost[v] += med_amount
            sev = "high" if med_amount >= HIGH_IMPACT_SHARE * typical_total else "medium"
            flags.append(Flag(sev, "missing_item", v, label,
                              f"Not in this quote. {len(present)} other vendor(s) priced it at about ₹{med_amount:,.0f}. "
                              f"Ask whether it is excluded or included elsewhere.",
                              impact_inr=med_amount))

        # 2. Price outliers: compare rate when units match, else line amount.
        if len(present) < 2:
            continue
        units = {merged[v][k]["unit"] for v in present}
        use_rate = len(units) == 1 and all(merged[v][k]["rate"] for v in present)
        for v in present:
            others = [w for w in present if w != v]
            mine = merged[v][k]["rate"] if use_rate else merged[v][k]["amount"]
            ref = median(merged[w][k]["rate"] if use_rate else merged[w][k]["amount"] for w in others)
            if not ref:
                continue
            what = f"₹{mine:,.0f}/{merged[v][k]['unit']}" if use_rate else f"₹{mine:,.0f}"
            ref_txt = f"₹{ref:,.0f}/{merged[v][k]['unit']}" if use_rate else f"₹{ref:,.0f}"
            spec = merged[v][k]["spec"]
            if mine > ref * OUTLIER_HIGH:
                extra = (mine - ref) * (merged[v][k]["quantity"] or 1) if use_rate else mine - ref
                flags.append(Flag("high" if extra >= 0.02 * typical_total else "medium", "price_high", v, label,
                                  f"{what} vs {ref_txt} from the others ({mine / ref - 1:+.0%}). "
                                  f"Spec: {spec or 'not stated'}.", impact_inr=extra))
            elif mine < ref * OUTLIER_LOW:
                flags.append(Flag("medium", "price_low", v, label,
                                  f"{what} vs {ref_txt} from the others ({mine / ref - 1:+.0%}). "
                                  f"Check the spec before treating this as a saving: {spec or 'not stated'}.",
                                  impact_inr=0.0))

    # 3. Maths errors and missing commercial terms.
    for q in quotes:
        flags.extend(_math_flags(q))
        for term, label in [("warranty", "Warranty"), ("timeline", "Timeline"), ("payment_terms", "Payment terms")]:
            if not q.get(term):
                flags.append(Flag("low", "missing_term", q["vendor_name"], label,
                                  f"{label} is not stated. Get it in writing before you award the order."))

    # 4. Summary with a like-for-like total: fill each vendor's gaps at the median price.
    rows = []
    for q in quotes:
        v = q["vendor_name"]
        gst = (_num(q.get("gst_percent")) or 18.0) / 100
        discount = _num(q.get("discount")) or 0.0
        quoted_pretax = line_totals[v] - discount
        like_for_like = quoted_pretax + gap_cost[v]
        vf = [f for f in flags if f.vendor == v]
        rows.append({
            "Vendor": v,
            "Quoted total (incl. GST)": _num(q.get("grand_total")) or quoted_pretax * (1 + gst),
            "Items quoted": len(merged[v]),
            "Items missing": sum(f.kind == "missing_item" for f in vf),
            "Cost of missing items": gap_cost[v],
            "Like-for-like total (incl. GST)": like_for_like * (1 + gst),
            "High-severity flags": sum(f.severity == "high" for f in vf),
            "Warranty": q.get("warranty") or "—",
            "Timeline": q.get("timeline") or "—",
        })
    summary = pd.DataFrame(rows)
    summary["Rank (like-for-like)"] = summary["Like-for-like total (incl. GST)"].rank(method="min").astype(int)
    summary["Rank (as quoted)"] = summary["Quoted total (incl. GST)"].rank(method="min").astype(int)

    return Comparison(vendors=vendors, amounts=amounts, specs=specs, summary=summary, flags=flags)
