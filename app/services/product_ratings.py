"""Read public nameplate values from the same specifications as the product editor."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Ratings:
    input: str
    output: str
    power: str
    frequency: str
    voltage: str  # Older records can have a voltage with no indication of direction.
    specifications: tuple[tuple[str, str], ...]

    @property
    def summary(self):
        if self.input and self.output:
            return f"{self.input} → {self.output}"
        if self.input:
            return f"Input {self.input}"
        if self.output:
            return f"Output {self.output}"
        return self.voltage or "Voltages on request"


_NAMES = {
    "input": ("input", "input voltage", "primary voltage", "primary", "ip voltage", "i p voltage", "vin", "input volts", "input volt"),
    "output": ("output", "output voltage", "secondary voltage", "secondary", "op voltage", "o p voltage", "vout", "output volts", "output volt"),
    "power": ("power rating", "rated power", "va rating", "va capacity"),
    "frequency": ("frequency", "rated frequency"),
    "voltage": ("voltage",),
}
_DEFAULT_UNIT = {"input": "V", "output": "V", "voltage": "V", "frequency": "Hz", "power": "VA"}


def _field(label):
    name = re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()
    # Custom labels may include the unit or a numbered secondary winding.
    match = re.search(r" (vac|vdc|kv|v|kva|va|khz|hz)$", name)
    unit = ""
    if match:
        name = name[:match.start()]
        unit = {"kv": "kV", "kva": "kVA", "khz": "kHz", "hz": "Hz"}.get(
            match[1], match[1].upper())
    name = re.sub(r" \d+$", "", name)
    return next((key for key, aliases in _NAMES.items() if name in aliases), None), unit


def _display(value, unit):
    # Keep entered units, tolerances and free text intact.
    if unit and re.fullmatch(r"\d[\d\s.,/–+-]*", value):
        return f"{value} {unit}"
    return value


def product_ratings(product):
    found = {key: [] for key in _NAMES}
    rows = []
    for row in product.specifications:
        library = row.specification
        label = (row.custom_name or (library and library.name) or "Specification").strip()
        raw = (row.value or "").strip()
        if not raw:
            continue
        field, unit = _field(label)
        unit = unit or (library and library.unit) or _DEFAULT_UNIT.get(field)
        value = _display(raw, unit) if field else raw
        rows.append((label, value))
        if field and value not in found[field]:
            found[field].append(value)

    for field, label, attr in (
        ("voltage", "Voltage", "voltage"), ("power", "Power rating", "power_rating"),
        ("frequency", "Frequency", "frequency"), (None, "Current", "current"),
        (None, "Phase", "phase"), (None, "Cooling", "cooling_type"),
        (None, "Dimensions", "dimensions"), (None, "Weight", "weight"),
        (None, "Efficiency", "efficiency"), (None, "Warranty", "warranty"),
    ):
        value = (getattr(product, attr) or "").strip()
        if not value or (field and found[field]):
            continue
        if field:
            value = _display(value, _DEFAULT_UNIT[field])
            found[field].append(value)
        if (label, value) not in rows:
            rows.append((label, value))

    values = {key: " / ".join(entries) for key, entries in found.items()}
    # Only explicit direction is safe. A slash can also mean multiple input taps.
    if values["voltage"] and not (values["input"] or values["output"]):
        pair = re.fullmatch(r"(.+?)\s*(?:→|->|\bto\b)\s*(.+)", values["voltage"], re.I)
        if pair:
            values["input"], values["output"] = (_display(v.strip(), "V") for v in pair.groups())
    return Ratings(**values, specifications=tuple(rows))
