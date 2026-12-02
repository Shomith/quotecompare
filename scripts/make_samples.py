"""Generate three realistic sample vendor quotes (PDF) for a 2BHK interior job,
plus the structured JSON that the extractor returns for them (used by demo mode).

Planted problems, so the demo shows every kind of flag:
- HomeNest is cheapest as quoted, but leaves out the wardrobe loft, kitchen accessories,
  installation and transport. Once those gaps are priced in, it is no longer cheapest.
- Urban Ply charges far more for the countertop, has one line where qty x rate does not
  match the amount, uses a cheaper wardrobe spec and states no warranty.
"""

import json
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "samples")

# (description, item_key, spec, qty, unit, rate, amount)
QUOTES = [
    {
        "vendor_name": "WoodCraft Interiors",
        "quote_date": "28 Nov 2026",
        "file": "woodcraft_interiors_quote.pdf",
        "address": "No. 14, 2nd Cross, HSR Layout, Bengaluru 560102",
        "items": [
            ("Modular kitchen - base cabinets", "kitchen_base_cabinets", "BWP ply, acrylic shutters", 42, "sqft", 1850, 77700),
            ("Modular kitchen - wall cabinets", "kitchen_wall_cabinets", "BWP ply, acrylic shutters", 30, "sqft", 1650, 49500),
            ("Quartz countertop 20mm", "kitchen_countertop", "Quartz, 20 mm", 22, "rft", 2400, 52800),
            ("Kitchen accessories (tandem baskets, cutlery tray, corner carousel)", "kitchen_accessories", "Hettich", 1, "lumpsum", 38000, 38000),
            ("Hardware - soft close hinges & channels", "kitchen_hardware", "Hettich soft-close", 1, "lumpsum", 14500, 14500),
            ("Master bedroom wardrobe (sliding)", "wardrobe", "BWP ply, laminate", 56, "sqft", 1550, 86800),
            ("Kids room wardrobe (hinged)", "wardrobe", "BWP ply, laminate", 42, "sqft", 1450, 60900),
            ("Wardrobe lofts", "wardrobe_loft", "BWP ply, laminate", 32, "sqft", 950, 30400),
            ("TV unit with back panel", "tv_unit", "MDF + veneer panel", 1, "lumpsum", 42000, 42000),
            ("Gypsum false ceiling with cove", "false_ceiling", "Saint-Gobain gypsum", 420, "sqft", 115, 48300),
            ("Installation & site supervision", "installation", None, 1, "lumpsum", 25000, 25000),
            ("Transport & handling", "transport", None, 1, "lumpsum", 8000, 8000),
        ],
        "discount": 15000,
        "gst_percent": 18,
        "warranty": "10 years on carcass, 1 year on hardware",
        "timeline": "45 working days from design sign-off",
        "payment_terms": "40% advance, 50% before dispatch, 10% on handover",
        "validity": "15 days",
        "exclusions": ["Civil work", "Electrical rewiring", "Appliances"],
    },
    {
        "vendor_name": "HomeNest Modular",
        "quote_date": "29 Nov 2026",
        "file": "homenest_modular_quote.pdf",
        "address": "Plot 7, Whitefield Main Road, Bengaluru 560066",
        "items": [
            ("Kitchen lower units", "kitchen_base_cabinets", "BWP ply, acrylic", 42, "sqft", 1850, 77700),
            ("Kitchen upper units", "kitchen_wall_cabinets", "BWP ply, acrylic", 30, "sqft", 1600, 48000),
            ("Countertop - quartz", "kitchen_countertop", "Quartz 20 mm", 22, "rft", 2300, 50600),
            ("Hinges, channels, handles", "kitchen_hardware", "Ebco soft-close", 1, "lumpsum", 11000, 11000),
            ("Wardrobe - master bedroom", "wardrobe", "BWP ply, laminate", 56, "sqft", 1560, 87360),
            ("Wardrobe - kids bedroom", "wardrobe", "BWP ply, laminate", 42, "sqft", 1480, 62160),
            ("Living room TV console", "tv_unit", "MDF, laminate", 1, "lumpsum", 38500, 38500),
            ("False ceiling (gypsum) incl. cove", "false_ceiling", "Gyproc", 420, "sqft", 118, 49560),
        ],
        "discount": 0,
        "gst_percent": 18,
        "warranty": "5 years on modular units",
        "timeline": "40 days",
        "payment_terms": "50% advance, 50% on delivery",
        "validity": "30 days",
        "exclusions": ["Installation charged extra at actuals", "Transport extra"],
    },
    {
        "vendor_name": "Urban Ply Studio",
        "quote_date": "30 Nov 2026",
        "file": "urban_ply_studio_quote.pdf",
        "address": "45/2, 100 Feet Road, Indiranagar, Bengaluru 560038",
        "items": [
            ("Base cabinets - kitchen", "kitchen_base_cabinets", "BWP ply, acrylic", 42, "sqft", 1900, 79800),
            ("Overhead cabinets - kitchen", "kitchen_wall_cabinets", "BWP ply, acrylic", 30, "sqft", 1700, 51000),
            ("Countertop", "kitchen_countertop", "Quartz 20 mm, imported", 22, "rft", 3900, 85800),
            ("Kitchen accessories package", "kitchen_accessories", "Blum", 1, "lumpsum", 41000, 41000),
            ("Kitchen hardware", "kitchen_hardware", "Blum soft-close", 1, "lumpsum", 16000, 16000),
            ("Wardrobes (2 nos, hinged)", "wardrobe", "MR ply, laminate", 98, "sqft", 980, 96040),
            ("Loft units above wardrobes", "wardrobe_loft", "MR ply, laminate", 32, "sqft", 900, 31800),
            ("TV wall unit", "tv_unit", "MDF + fluted panel", 1, "lumpsum", 45000, 45000),
            ("False ceiling", "false_ceiling", "Gypsum", 420, "sqft", 120, 50400),
            ("Fitting & installation", "installation", None, 1, "lumpsum", 22000, 22000),
            ("Delivery", "transport", None, 1, "lumpsum", 6000, 6000),
        ],
        "discount": 10000,
        "gst_percent": 18,
        "warranty": None,
        "timeline": "50 days",
        "payment_terms": "60% advance, 40% on completion",
        "validity": "7 days",
        "exclusions": [],
    },
]


def totals(q):
    sub = sum(i[6] for i in q["items"])
    base = sub - q["discount"]
    gst = round(base * q["gst_percent"] / 100)
    return sub, gst, base + gst


def make_pdf(q, path):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm)
    small = styles["BodyText"].clone("small", fontSize=8.5, leading=11)
    story = [
        Paragraph(f"<b>{q['vendor_name']}</b>", styles["Title"]),
        Paragraph(q["address"], small),
        Spacer(1, 6),
        Paragraph(f"<b>QUOTATION</b> &nbsp; Date: {q['quote_date']} &nbsp; Valid for: {q['validity']}", small),
        Paragraph("Client: Sharma Residence, 2BHK, Sobha Dream Acres, Bengaluru &nbsp; | &nbsp; "
                  "Designer: Studio Aangan", small),
        Spacer(1, 8),
    ]
    rows = [["#", "Description", "Material / Spec", "Qty", "Unit", "Rate (Rs.)", "Amount (Rs.)"]]
    for n, (desc, _k, spec, qty, unit, rate, amt) in enumerate(q["items"], 1):
        rows.append([str(n), Paragraph(desc, small), Paragraph(spec or "-", small), f"{qty:g}", unit,
                     f"{rate:,.0f}", f"{amt:,.0f}"])
    sub, gst, total = totals(q)
    rows.append(["", "", "", "", "", "Subtotal", f"{sub:,.0f}"])
    if q["discount"]:
        rows.append(["", "", "", "", "", "Discount", f"-{q['discount']:,.0f}"])
    rows.append(["", "", "", "", "", f"GST {q['gst_percent']}%", f"{gst:,.0f}"])
    rows.append(["", "", "", "", "", "Grand total", f"{total:,.0f}"])
    t = Table(rows, colWidths=[8 * mm, 58 * mm, 40 * mm, 12 * mm, 16 * mm, 20 * mm, 24 * mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDEDED")),
        ("GRID", (0, 0), (-1, len(q["items"])), 0.4, colors.grey),
        ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONT", (5, -1), (-1, -1), "Helvetica-Bold", 9),
    ]))
    story += [t, Spacer(1, 10), Paragraph("<b>Terms</b>", small)]
    terms = [("Warranty", q["warranty"]), ("Timeline", q["timeline"]), ("Payment", q["payment_terms"])]
    for label, val in terms:
        if val:
            story.append(Paragraph(f"{label}: {val}", small))
    if q["exclusions"]:
        story.append(Paragraph("Exclusions: " + "; ".join(q["exclusions"]), small))
    story += [Spacer(1, 14), Paragraph("Authorised signatory", small)]
    doc.build(story)


def to_extracted(q):
    sub, gst, total = totals(q)
    return {
        "vendor_name": q["vendor_name"],
        "quote_date": q["quote_date"],
        "source_file": q["file"],
        "line_items": [
            {"description": d, "item_key": k, "material_spec": s, "quantity": qty, "unit": u,
             "unit_price": r, "amount": a}
            for d, k, s, qty, u, r, a in q["items"]
        ],
        "subtotal": sub,
        "discount": q["discount"] or None,
        "gst_percent": q["gst_percent"],
        "gst_amount": gst,
        "grand_total": total,
        "warranty": q["warranty"],
        "timeline": q["timeline"],
        "payment_terms": q["payment_terms"],
        "validity": q["validity"],
        "exclusions": q["exclusions"],
    }


if __name__ == "__main__":
    (OUT / "pdfs").mkdir(parents=True, exist_ok=True)
    (OUT / "extracted").mkdir(parents=True, exist_ok=True)
    for q in QUOTES:
        make_pdf(q, OUT / "pdfs" / q["file"])
        (OUT / "extracted" / q["file"].replace(".pdf", ".json")).write_text(json.dumps(to_extracted(q), indent=2))
        print("wrote", q["file"], "grand total", f"{totals(q)[2]:,}")
