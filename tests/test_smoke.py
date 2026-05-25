"""Smoke tests — parser handles a small synthetic OAI-PMH response."""

from __future__ import annotations

import json
import os
import tempfile

from arxiv_oai_harvester import (
    Harvester,
    HarvesterConfig,
    HarvestRecord,
    StateStore,
)
from arxiv_oai_harvester.parser import parse_response


SAMPLE_OAI = """<?xml version="1.0" encoding="UTF-8"?>
<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
  <responseDate>2026-05-01T00:00:00Z</responseDate>
  <ListRecords>
    <record>
      <header>
        <identifier>oai:arXiv.org:2401.00001</identifier>
        <datestamp>2024-01-02</datestamp>
      </header>
      <metadata>
        <arXiv xmlns="http://arxiv.org/OAI/arXiv/">
          <id>2401.00001v2</id>
          <created>2024-01-01</created>
          <title>A Demo Paper</title>
          <abstract>An abstract.</abstract>
          <categories>cs.AI math.OC</categories>
          <authors>
            <author><forenames>Jane</forenames><keyname>Doe</keyname></author>
            <author><forenames>John</forenames><keyname>Roe</keyname></author>
          </authors>
        </arXiv>
      </metadata>
    </record>
    <resumptionToken>tok-next</resumptionToken>
  </ListRecords>
</OAI-PMH>
"""


def test_parser_extracts_record():
    records, token = parse_response(SAMPLE_OAI, ("cs", "math"))
    assert token == "tok-next"
    assert len(records) == 1
    r = records[0]
    assert r.arxiv_id == "2401.00001"  # version suffix stripped
    assert "Jane Doe" in r.authors
    assert r.categories == ["cs.AI", "math.OC"]


def test_parser_filters_by_prefix():
    records, _ = parse_response(SAMPLE_OAI, ("astro-ph",))
    assert records == []


def test_state_store_round_trip():
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "state.json")
        store = StateStore(path)
        s = store.load()
        s["completed_weeks"].append("2024-01-01_2024-01-07")
        s["total_inserted"] = 42
        store.save(s)

        store2 = StateStore(path)
        s2 = store2.load()
        assert s2["total_inserted"] == 42
        assert "2024-01-01_2024-01-07" in s2["completed_weeks"]


def test_config_constructs():
    cfg = HarvesterConfig(on_records=lambda rs: len(rs), state_path="/tmp/x.json")
    h = Harvester(cfg)
    assert h.config.wanted_prefixes  # default non-empty
