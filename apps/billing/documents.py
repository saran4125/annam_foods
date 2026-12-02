"""Safe download names and meal labels from saved order-line metadata."""
import re

MEAL_LABELS = {"breakfast": "Breakfast", "lunch": "Lunch", "dinner": "Dinner"}

def document_filename(reference, prefix="Invoice"):
    safe = re.sub(r"[^A-Za-z0-9_-]+", "-", str(reference or "")).strip("-_")[:120] or "order"
    return f"{prefix}_{safe}.pdf"

def line_meal_key(line, fallback=""):
    value = line.get("meal_key", line.get("meal_label", fallback))
    key = str(value or "").strip().lower()
    return key if key in (*MEAL_LABELS, "snacks") else ""
