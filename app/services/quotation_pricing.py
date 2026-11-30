"""Server-side INR quotation pricing. Rates are selected by the owner."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date

CENT = Decimal("0.01")

def decimal_value(value, maximum, label):
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number > Decimal(str(maximum)):
            raise ValueError(f"Invalid {label}.")
        return number.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid {label}.") from None

def money(value):
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))

def calculate(items, tax_mode):
    if tax_mode not in ("none", "intra", "inter"):
        raise ValueError("Select a tax treatment.")
    if not 1 <= len(items) <= 30:
        raise ValueError("Add between 1 and 30 line items.")
    rows = []
    subtotal = discount_total = taxable_total = cgst = sgst = igst = Decimal("0")
    for item in items:
        description = str(item.get("description", "")).strip()
        model = str(item.get("model", "")).strip()
        hsn = str(item.get("hsn", "")).strip()
        if not description or len(description) > 400 or len(model) > 100 or len(hsn) > 12:
            raise ValueError("Check item descriptions, models and HSN codes.")
        try:
            qty = int(str(item.get("quantity", "")))
        except (TypeError, ValueError):
            raise ValueError("Quantity must be a whole number.") from None
        if not 1 <= qty <= 1000000:
            raise ValueError("Quantity must be between 1 and 1,000,000.")
        price = decimal_value(item.get("unit_price"), 100000000, "unit price")
        discount = decimal_value(item.get("discount", 0), 100, "discount percentage")
        entered_rate = decimal_value(item.get("gst_rate", item.get("gst", 0)), 100, "GST percentage")
        rate = Decimal("0") if tax_mode == "none" else entered_rate
        gross = qty * price
        reduction = (gross * discount / 100).quantize(CENT, rounding=ROUND_HALF_UP)
        taxable = gross - reduction
        c = s = i = Decimal("0")
        if tax_mode == "intra":
            c = s = (taxable * rate / 200).quantize(CENT, rounding=ROUND_HALF_UP)
        elif tax_mode == "inter":
            i = (taxable * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP)
        total = taxable + c + s + i
        rows.append(dict(description=description, model=model, hsn=hsn, quantity=qty,
                         unit_price=money(price), discount=money(discount), gst=money(rate), gst_rate=money(entered_rate),
                         gross=money(gross), discount_amount=money(reduction), taxable=money(taxable),
                         cgst=money(c), sgst=money(s), igst=money(i), total=money(total)))
        subtotal += gross
        discount_total += reduction
        taxable_total += taxable
        cgst += c
        sgst += s
        igst += i
    return dict(items=rows, tax_mode=tax_mode, subtotal=money(subtotal), discount_total=money(discount_total),
                taxable_total=money(taxable_total), cgst=money(cgst), sgst=money(sgst), igst=money(igst),
                total=money(taxable_total + cgst + sgst + igst))

def validate_validity(value):
    try:
        result = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Enter a valid expiry date.") from None
    if result < date.today():
        raise ValueError("Validity cannot end in the past.")
    return result.isoformat()
