import json
from pathlib import Path

import pytest

from quotecompare.compare import compare_quotes
from quotecompare.report import to_excel, vendor_questions

SAMPLES = Path(__file__).resolve().parent.parent / "samples" / "extracted"


def load():
    return [json.loads(p.read_text()) for p in sorted(SAMPLES.glob("*.json"))]


def item(desc, key, amount, qty=None, unit=None, rate=None, spec=None):
    return {"description": desc, "item_key": key, "amount": amount, "quantity": qty,
            "unit": unit, "unit_price": rate, "material_spec": spec}


def test_cheapest_as_quoted_is_not_cheapest_like_for_like():
    s = compare_quotes(load()).summary.set_index("Vendor")
    assert s["Quoted total (incl. GST)"].idxmin() == "HomeNest Modular"
    assert s.loc["HomeNest Modular", "Items missing"] == 4
    assert s["Like-for-like total (incl. GST)"].idxmin() != "HomeNest Modular"


def test_planted_problems_are_flagged():
    flags = compare_quotes(load()).flags
    got = {(f.vendor, f.kind, f.item) for f in flags}
    assert ("HomeNest Modular", "missing_item", "Wardrobe loft") in got
    assert ("Urban Ply Studio", "price_high", "Kitchen countertop") in got
    assert ("Urban Ply Studio", "price_low", "Wardrobe") in got
    assert ("Urban Ply Studio", "math_error", "Loft units above wardrobes") in got
    assert ("Urban Ply Studio", "missing_term", "Warranty") in got
    # The clean, complete quote should have no high-severity flags.
    assert not [f for f in flags if f.vendor == "WoodCraft Interiors" and f.severity == "high"]


def test_split_lines_are_merged_and_rate_compared():
    a = {"vendor_name": "A", "line_items": [
        item("Wardrobe 1", "wardrobe", 50000, 50, "sqft", 1000),
        item("Wardrobe 2", "wardrobe", 50000, 50, "sqft", 1000)]}
    b = {"vendor_name": "B", "line_items": [item("Wardrobes", "wardrobe", 100000, 100, "sqft", 1000)]}
    comp = compare_quotes([a, b])
    assert comp.amounts.loc["Wardrobe", "A"] == 100000
    assert not [f for f in comp.flags if f.kind.startswith("price")]


def test_other_items_fuzzy_matched_across_vendors():
    a = {"vendor_name": "A", "line_items": [item("Glass partition", "other:glass_partition", 30000)]}
    b = {"vendor_name": "B", "line_items": [item("Glass partition work", "other:glass_partition_work", 31000)]}
    comp = compare_quotes([a, b])
    assert len(comp.amounts) == 1
    assert not [f for f in comp.flags if f.kind == "missing_item"]


def test_grand_total_error():
    q = {"vendor_name": "A", "line_items": [item("TV unit", "tv_unit", 10000)],
         "subtotal": 10000, "gst_percent": 18, "gst_amount": 1800, "grand_total": 12500,
         "warranty": "1y", "timeline": "x", "payment_terms": "x"}
    other = {"vendor_name": "B", "line_items": [item("TV unit", "tv_unit", 10000)]}
    kinds = {(f.vendor, f.item) for f in compare_quotes([q, other]).flags if f.kind == "math_error"}
    assert ("A", "Grand total") in kinds


def test_needs_two_quotes():
    with pytest.raises(ValueError):
        compare_quotes(load()[:1])


def test_outputs_build():
    comp = compare_quotes(load())
    msgs = vendor_questions(comp)
    assert "Wardrobe loft" in msgs["HomeNest Modular"]
    assert to_excel(comp)[:2] == b"PK"  # xlsx is a zip file
