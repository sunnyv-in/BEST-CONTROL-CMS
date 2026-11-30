"""Validate product specification rows before adding them to the transaction."""
from app.extensions import db
from app.models import ProductSpecification, SpecificationLibrary

MAX_ROWS = 100
MAX_VALUE = 4000

def save_product_specifications(product, request):
    ids = request.form.getlist("specification_id[]")
    values = request.form.getlist("specification_value[]")
    names = request.form.getlist("custom_specification_name[]")
    custom_values = request.form.getlist("custom_specification_value[]")
    if len(ids) != len(values) or len(names) != len(custom_values):
        raise ValueError("Specification rows are incomplete.")
    if len(ids) + len(names) > MAX_ROWS:
        raise ValueError("Add no more than 100 specifications.")
    rows = []
    for raw_id, raw_value in zip(ids, values):
        if not raw_id:
            continue
        try:
            ident = int(raw_id)
        except (TypeError, ValueError):
            raise ValueError("Choose a valid specification.") from None
        if not 0 < ident <= 2147483647:
            raise ValueError("Choose a valid specification.")
        library = db.session.get(SpecificationLibrary, ident)
        if library is None or not library.is_active:
            raise ValueError("Choose an active library specification.")
        value = raw_value.strip()
        if len(value) > MAX_VALUE:
            raise ValueError("Specification value is too long.")
        rows.append(dict(specification_library_id=ident, value=value))
    for raw_name, raw_value in zip(names, custom_values):
        name, value = raw_name.strip(), raw_value.strip()
        if not name:
            if value:
                raise ValueError("Enter a name for the custom specification.")
            continue
        if len(name) > 120 or len(value) > MAX_VALUE:
            raise ValueError("Custom specification name or value is too long.")
        rows.append(dict(custom_name=name, value=value))
    for index, row in enumerate(rows):
        db.session.add(ProductSpecification(product_id=product.id, display_order=index, **row))
