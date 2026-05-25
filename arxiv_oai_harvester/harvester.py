"""Bulk arXiv OAI-PMH harvester with weekly chunking and resumable state."""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable, Iterable, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .parser import HarvestRecord, parse_response
from .state import StateStore

OAI_BASE = "https://oaipmh.arxiv.org/oai"

DEFAULT_WANTED_PREFIXES: tuple[str, ...] = (
    "astro-ph", "cond-mat", "gr-qc", "hep-ex", "hep-lat", "hep-ph",
    "hep-th", "math-ph", "nlin", "nucl-ex", "nucl-th", "physics",
    "quant-ph", "math", "cs", "q-bio", "q-fin", "stat", "eess", "econ",
)

DEFAULT_USER_AGENTS: tuple[str, ...] = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/122.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/115.0",
    "ArxivOaiHarvester/0.1 (https://github.com/ilikeafrica/arxiv-oai-harvester)",
)


# Callback receives a list of newly-fetched records and returns # actually inserted.
OnRecordsCallback = Callable[[list[HarvestRecord]], int]


@dataclass
class HarvesterConfig:
    """Configuration for the OAI-PMH harvester.

    Attributes:
        on_records: User callback. Receives a batch of records, returns the
            number actually persisted (typically inserted into a DB).
        state_path: JSON file storing completed weeks + cumulative insert count.
        wanted_prefixes: arXiv top-level category prefixes to keep
            (e.g. "cs", "math", "physics"). Empty tuple keeps everything.
        oai_base: OAI endpoint URL.
        user_agents: List of UAs to rotate across (basic load smoothing).
        request_timeout_sec: Per-HTTP-request timeout.
        max_retries: Max HTTP retries per page.
        per_page_sleep_range: (min, max) seconds between successful pages.
        per_week_sleep_range: (min, max) seconds between weeks.
    """

    on_records: OnRecordsCallback
    state_path: str
    wanted_prefixes: tuple[str, ...] = DEFAULT_WANTED_PREFIXES
    oai_base: str = OAI_BASE
    user_agents: tuple[str, ...] = DEFAULT_USER_AGENTS
    request_timeout_sec: int = 60
    max_retries: int = 5
    per_page_sleep_range: tuple[float, float] = (1.5, 3.0)
    per_week_sleep_range: tuple[float, float] = (1.0, 3.0)


class Harvester:
    """Stateful OAI-PMH harvester."""

    def __init__(self, config: HarvesterConfig, logger: logging.Logger | None = None) -> None:
        self.config = config
        self.state = StateStore(config.state_path)
        self.logger = logger or logging.getLogger("arxiv_oai_harvester")

    def _fetch(self, url: str) -> str | None:
        cfg = self.config
        for attempt in range(cfg.max_retries):
            try:
                req = Request(url, headers={"User-Agent": random.choice(cfg.user_agents)})
                with urlopen(req, timeout=cfg.request_timeout_sec) as resp:
                    return resp.read().decode("utf-8")
            except HTTPError as e:
                if e.code == 503:
                    retry_after = int(e.headers.get("Retry-After", 30))
                    self.logger.warning("503; waiting %ss", retry_after)
                    time.sleep(retry_after + random.uniform(1, 5))
                elif e.code == 429:
                    wait = 60 * (attempt + 1)
                    self.logger.warning("429; waiting %ss", wait)
                    time.sleep(wait)
                else:
                    self.logger.warning("HTTP %s on attempt %s", e.code, attempt + 1)
                    time.sleep(10)
            except URLError as e:
                self.logger.warning("URLError attempt %s: %s", attempt + 1, e.reason)
                time.sleep(15)
            except Exception as e:
                self.logger.warning("Error attempt %s: %s", attempt + 1, e)
                time.sleep(10)
        return None

    def harvest_week(self, week_from: date, week_until: date) -> tuple[int, int]:
        """Harvest one week. Returns (fetched, inserted)."""
        cfg = self.config
        url: str | None = (
            f"{cfg.oai_base}?verb=ListRecords&metadataPrefix=arXiv"
            f"&from={week_from.isoformat()}&until={week_until.isoformat()}"
        )

        page = 0
        week_inserted = 0
        week_fetched = 0
        while url:
            page += 1
            self.logger.info("Page %d: %s...", page, url[:90])
            xml_text = self._fetch(url)
            if not xml_text:
                self.logger.warning("Failed page %d; aborting week", page)
                break
            try:
                records, token = parse_response(xml_text, cfg.wanted_prefixes)
            except RuntimeError as e:
                self.logger.warning("OAI error: %s", e)
                break
            week_fetched += len(records)
            inserted = cfg.on_records(records) if records else 0
            week_inserted += inserted
            if token:
                url = f"{cfg.oai_base}?verb=ListRecords&resumptionToken={token}"
                time.sleep(random.uniform(*cfg.per_page_sleep_range))
            else:
                url = None
        return week_fetched, week_inserted

    def harvest_range(self, start: date, end: date) -> tuple[int, int]:
        """Harvest every week between start and end, with progress persistence."""
        state = self.state.load()
        total_fetched = 0
        total_inserted = 0
        for wf, wu in _week_ranges(start, end):
            key = f"{wf}_{wu}"
            if key in state["completed_weeks"]:
                self.logger.info("SKIP %s ~ %s (already done)", wf, wu)
                continue
            self.logger.info("Processing %s ~ %s", wf, wu)
            try:
                fetched, inserted = self.harvest_week(wf, wu)
            except KeyboardInterrupt:
                self.logger.info("User interrupted; state saved")
                break
            except Exception as e:
                self.logger.error("Week error: %s", e)
                time.sleep(30)
                continue
            total_fetched += fetched
            total_inserted += inserted
            state["total_inserted"] += inserted
            state["completed_weeks"].append(key)
            self.state.save(state)
            self.logger.info(
                "Done %s ~ %s: %d fetched / %d new (cum %d)",
                wf, wu, fetched, inserted, state["total_inserted"],
            )
            time.sleep(random.uniform(*self.config.per_week_sleep_range))
        return total_fetched, total_inserted


def _week_ranges(start: date, end: date) -> Iterable[tuple[date, date]]:
    cur = start
    while cur <= end:
        week_end = min(cur + timedelta(days=6), end)
        yield cur, week_end
        cur = week_end + timedelta(days=1)
