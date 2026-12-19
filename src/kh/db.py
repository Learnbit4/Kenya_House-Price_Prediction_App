import json
import os
from datetime import datetime

from sqlalchemy import create_engine, text

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def get_engine():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return create_engine(url, pool_pre_ping=True)


def store_raw(engine, source: str, source_listing_id: str, url: str, payload: dict,
              scraped_at: datetime | None = None) -> None:
    """Insert one raw scrape. Duplicate (source, id, scraped_at) rows are ignored."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT IGNORE INTO raw_listings "
                "(source, source_listing_id, url, scraped_at, raw_payload) "
                "VALUES (:source, :sid, :url, :ts, :payload)"
            ),
            {
                "source": source,
                "sid": source_listing_id,
                "url": url,
                "ts": scraped_at or datetime.utcnow(),
                "payload": json.dumps(payload, ensure_ascii=False),
            },
        )
