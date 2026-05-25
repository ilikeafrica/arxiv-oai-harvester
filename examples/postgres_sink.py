"""Example: harvest into a PostgreSQL `papers` table."""

from __future__ import annotations

import os
from datetime import date

import psycopg2
import psycopg2.extras

from arxiv_oai_harvester import Harvester, HarvesterConfig, HarvestRecord


DSN = os.environ["POSTGRES_DSN"]


def insert_new(records: list[HarvestRecord]) -> int:
    if not records:
        return 0
    conn = psycopg2.connect(DSN)
    try:
        with conn.cursor() as cur:
            ids = [r.arxiv_id for r in records]
            cur.execute("SELECT arxiv_id FROM papers WHERE arxiv_id = ANY(%s)", (ids,))
            existing = {r[0] for r in cur.fetchall()}
            new = [r for r in records if r.arxiv_id not in existing]
            if not new:
                return 0
            values = [
                (r.arxiv_id, r.title, r.abstract, r.authors,
                 psycopg2.extras.Json(r.categories), r.publication_date)
                for r in new
            ]
            psycopg2.extras.execute_values(
                cur,
                "INSERT INTO papers (arxiv_id, title, abstract, authors, categories, publication_date) "
                "VALUES %s ON CONFLICT (arxiv_id) DO NOTHING",
                values,
                page_size=500,
            )
        conn.commit()
        return len(new)
    finally:
        conn.close()


def main() -> None:
    import logging

    logging.basicConfig(level=logging.INFO)
    h = Harvester(HarvesterConfig(on_records=insert_new, state_path="./oai_state.json"))
    h.harvest_range(date(2024, 1, 1), date.today())


if __name__ == "__main__":
    main()
