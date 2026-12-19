"""Verify the database connection and that all three tables exist."""
from sqlalchemy import inspect

from kh.db import get_engine

EXPECTED = {"dim_locations", "raw_listings", "property_listings"}

engine = get_engine()
found = set(inspect(engine).get_table_names())
print("Tables found:", sorted(found))
missing = EXPECTED - found
if missing:
    raise SystemExit(f"MISSING tables: {sorted(missing)}. Run sql/schema.sql.")
print("OK: schema is in place.")
