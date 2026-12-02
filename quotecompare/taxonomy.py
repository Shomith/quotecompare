"""Canonical item keys for home-interior quotes.

Vendors name the same thing in different ways ("Kitchen base unit", "Base cabinets
- BWP ply", "Lower kitchen cabinets"). The extractor maps every line item to one of
these keys so that items can be compared across vendors. Anything that does not fit
gets an "other:<slug>" key and is matched by fuzzy name instead.
"""

CANONICAL_ITEMS: dict[str, str] = {
    # Kitchen
    "kitchen_base_cabinets": "Kitchen base cabinets",
    "kitchen_wall_cabinets": "Kitchen wall cabinets",
    "kitchen_tall_unit": "Kitchen tall / pantry unit",
    "kitchen_countertop": "Kitchen countertop",
    "kitchen_backsplash": "Kitchen backsplash / dado",
    "kitchen_hardware": "Kitchen hardware (hinges, channels, handles)",
    "kitchen_accessories": "Kitchen accessories (baskets, cutlery tray, corner unit)",
    "kitchen_sink": "Kitchen sink & faucet",
    "kitchen_appliances": "Kitchen appliances (hob, chimney)",
    # Wardrobes & storage
    "wardrobe": "Wardrobe",
    "wardrobe_loft": "Wardrobe loft",
    "wardrobe_accessories": "Wardrobe accessories",
    "tv_unit": "TV unit",
    "shoe_rack": "Shoe rack",
    "crockery_unit": "Crockery unit",
    "study_unit": "Study table / unit",
    "bed": "Bed / bed with storage",
    "bedside_table": "Bedside table",
    "dresser": "Dresser / vanity",
    "pooja_unit": "Pooja unit",
    # Civil & services
    "false_ceiling": "False ceiling",
    "painting": "Painting",
    "electrical": "Electrical work",
    "lighting_fixtures": "Lighting fixtures",
    "flooring": "Flooring",
    "wallpaper": "Wallpaper / wall panelling",
    "plumbing": "Plumbing",
    "demolition": "Demolition / debris removal",
    # Charges
    "design_fee": "Design fee",
    "installation": "Installation / labour",
    "transport": "Transport / delivery",
    "deep_cleaning": "Deep cleaning",
}


def label_for(key: str) -> str:
    if key in CANONICAL_ITEMS:
        return CANONICAL_ITEMS[key]
    if key.startswith("other:"):
        return key[len("other:"):].replace("_", " ").replace("-", " ").strip().capitalize()
    return key
