# arxiv-oai-harvester

> Bulk arXiv metadata harvester via OAI-PMH with resumable progress and pluggable persistence.

![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![License](https://img.shields.io/badge/license-MIT-green)

## What it does

Harvests arXiv metadata at scale through the OAI-PMH endpoint (`oaipmh.arxiv.org`) one week at a time, paginating via `resumptionToken`. Persists progress to a JSON file so interrupted runs resume cleanly. Filters records by top-level arXiv category prefix (e.g. `cs`, `math`, `physics`). Hands parsed records to a user-supplied callback — the library itself never touches a database.

## Why this exists

Originally built for an arxiv paper aggregator project where it bulk-loaded several hundred thousand arXiv records into PostgreSQL. The original script was tied to a specific schema and config module. This version separates concerns: the harvester knows about OAI-PMH; you implement the `on_records` callback to persist however you like.

## Installation

```bash
pip install git+https://github.com/ilikeafrica/arxiv-oai-harvester.git
```

(Not on PyPI yet. Install from GitHub directly.)

## Quick start

```python
from datetime import date
from arxiv_oai_harvester import Harvester, HarvesterConfig

def my_sink(records):
    # Insert into your DB / write JSONL / send to a queue.
    print(f"received {len(records)} records")
    return len(records)  # report how many were "inserted"

h = Harvester(HarvesterConfig(
    on_records=my_sink,
    state_path="./oai_state.json",
    wanted_prefixes=("cs", "math"),  # optional filter
))
h.harvest_range(date(2024, 1, 1), date.today())
```

### CLI (dry-run only — replace callback for real ingestion)

```bash
python -m arxiv_oai_harvester --from 2024-01-01 --until 2024-12-31 --state ./state.json
```

## API

| Symbol | Purpose |
|---|---|
| `HarvesterConfig(on_records, state_path, wanted_prefixes=..., ...)` | All knobs. |
| `Harvester(config, logger=None)` | The orchestrator. |
| `harvester.harvest_week(week_from, week_until)` | One week, no state writes. |
| `harvester.harvest_range(start, end)` | Full range with progress persistence. |
| `HarvestRecord` | `arxiv_id`, `title`, `abstract`, `authors`, `categories`, `publication_date`. |
| `StateStore(path)` | JSON-backed state utility (used internally; exposed for inspection). |

## Configuration

| Option | Default | Notes |
|---|---|---|
| `on_records` | required | `Callable[[list[HarvestRecord]], int]`. Return count actually persisted. |
| `state_path` | required | JSON file for completed-weeks tracking. |
| `wanted_prefixes` | full physics+CS+math+stat set | Empty tuple = no filter. |
| `oai_base` | `https://oaipmh.arxiv.org/oai` | Override only if mirroring. |
| `user_agents` | three defaults | Rotated per request. |
| `request_timeout_sec` | `60` | Per-HTTP-request timeout. |
| `max_retries` | `5` | Retries per page (handles 429/503). |
| `per_page_sleep_range` | `(1.5, 3.0)` | Politeness cooldown. |
| `per_week_sleep_range` | `(1.0, 3.0)` | |

## Limitations / Non-goals

- Does NOT fetch PDFs, source files, or full-text — only OAI-PMH metadata.
- Does NOT deduplicate — your `on_records` callback owns dedup logic.
- Does NOT include rate-limit prediction — reacts to 429/503 responses.
- Author parsing concatenates `forenames + keyname`; complex/affiliated formats are flattened.
- Treats version-suffixed IDs (`2401.00001v2`) as bare `2401.00001` — if you need version tracking, do it in your callback.

## License

MIT — see LICENSE.
