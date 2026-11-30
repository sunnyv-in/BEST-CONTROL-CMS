"""Offline, explicit-ID cleanup of archived test quotations only."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

TEST_MARKER = re.compile(r"(?<![\w])TEST(?![\w])", re.IGNORECASE)

def reference_ids(references):
    ids = set()
    for reference in references:
        match = re.fullmatch(r"BCQ-([0-9]{6,12})", reference.strip().upper())
        if not match or not 0 < int(match[1]) <= 2**63-1:
            raise ValueError("Use explicit quotation references, e.g. BCQ-000001.")
        ids.add(int(match[1]))
    if not ids or len(ids) > 100:
        raise ValueError("Select between 1 and 100 exact quotation references.")
    return sorted(ids)

def marked(name, company):
    return any(TEST_MARKER.search(str(value or "")) for value in (name, company))

def inspect_selection(conn, ids):
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"""SELECT q.id, q.previous_id, q.status, q.archived_at, q.payload,
                   e.customer_name, e.company_name
            FROM commercial_quotes q
            JOIN quote_requests e ON e.id = q.enquiry_id
            WHERE q.id IN ({placeholders}) ORDER BY q.id""", ids).fetchall()
    if len(rows) != len(ids):
        raise ValueError("One or more selected quotations are missing. Preview the exact remaining references.")
    selected = set(ids)
    children = conn.execute(
        f"SELECT id FROM commercial_quotes WHERE previous_id IN ({placeholders})", ids
    ).fetchall()
    if any(row[0] not in selected for row in children):
        raise ValueError("An unselected revision depends on a selected quotation. Select the entire test revision chain.")
    result = []
    for id, previous, status, archived, payload, name, company in rows:
        if archived is None:
            raise ValueError(f"BCQ-{id:06d} is active. Move it to Trash first.")
        if previous is not None and previous not in selected:
            raise ValueError(f"BCQ-{id:06d} belongs to an incomplete revision chain. Select its previous quotation too.")
        try:
            customer = json.loads(payload)["customer"]
            if not isinstance(customer, dict):
                raise ValueError("Invalid customer payload.")
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"BCQ-{id:06d} has an invalid customer payload.") from exc
        if not marked(name, company) or not marked(customer.get("name"), customer.get("company")):
            raise ValueError(f"BCQ-{id:06d} is not explicitly TEST-marked in both enquiry and quotation. Refusing cleanup.")
        result.append({"id": id, "previous_id": previous, "status": status,
                       "reference": f"BCQ-{id:06d}"})
    # Calculate dependency-safe leaf-first deletion order without assuming IDs are chronological.
    remaining = {row["id"]: row["previous_id"] for row in result}
    order = []
    while remaining:
        parents = set(remaining.values())
        leaves = sorted(set(remaining) - parents, reverse=True)
        if not leaves:
            raise ValueError("Invalid circular revision chain. Nothing deleted.")
        for leaf in leaves:
            order.append(leaf)
            del remaining[leaf]
    return result, order

def cleanup_quotes(database, references, *, apply=False, expected=None):
    """Preview or atomically delete exactly the chosen test quotations."""
    ids = reference_ids(references)
    path = Path(database).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Local database file not found.")
    mode = "rw" if apply else "ro"
    with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=10)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            conn.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
            records, order = inspect_selection(conn, ids)
            if apply:
                if expected is None or records != expected:
                    raise ValueError("Selection changed since preview. Run cleanup again.")
                updated = conn.execute(
                    """UPDATE commercial_quote_counter
                       SET last_id = MAX(last_id, (SELECT COALESCE(MAX(id),0) FROM commercial_quotes))
                       WHERE id=1""")
                if updated.rowcount != 1:
                    raise ValueError("Quotation numbering counter missing. Apply database migrations first.")
                for id in order:
                    deleted = conn.execute("DELETE FROM commercial_quotes WHERE id=?", (id,))
                    if deleted.rowcount != 1:
                        raise ValueError("Quotation changed during cleanup.")
                conn.commit()
            else:
                conn.rollback()
            return records
        except Exception:
            conn.rollback()
            raise
