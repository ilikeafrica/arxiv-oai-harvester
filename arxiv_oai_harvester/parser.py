"""OAI-PMH XML parser for arXiv records."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Sequence

NS = {
    "oai": "http://www.openarchives.org/OAI/2.0/",
    "arxiv": "http://arxiv.org/OAI/arXiv/",
}


@dataclass
class HarvestRecord:
    arxiv_id: str
    title: str
    abstract: str
    authors: str
    categories: list[str]
    publication_date: date | None


def parse_response(
    xml_text: str,
    wanted_prefixes: Sequence[str],
) -> tuple[list[HarvestRecord], str | None]:
    """Parse an OAI-PMH ListRecords response.

    Returns: (records, resumption_token).
    Raises: RuntimeError on OAI <error> element.
    """
    root = ET.fromstring(xml_text)

    error_el = root.find("oai:error", NS)
    if error_el is not None:
        raise RuntimeError(f"OAI Error [{error_el.get('code')}]: {error_el.text}")

    records: list[HarvestRecord] = []
    list_records = root.find("oai:ListRecords", NS)
    if list_records is None:
        return records, None

    wanted = set(wanted_prefixes)

    for record_el in list_records.findall("oai:record", NS):
        header = record_el.find("oai:header", NS)
        if header is not None and header.get("status") == "deleted":
            continue

        meta_el = record_el.find("oai:metadata", NS)
        if meta_el is None:
            continue
        arxiv_el = meta_el.find("arxiv:arXiv", NS)
        if arxiv_el is None:
            continue

        def txt(tag: str) -> str:
            el = arxiv_el.find(f"arxiv:{tag}", NS)
            return el.text.strip() if el is not None and el.text else ""

        arxiv_id = txt("id")
        if not arxiv_id:
            continue
        if "v" in arxiv_id:
            arxiv_id = arxiv_id.split("v")[0]

        cats_raw = txt("categories")
        if not cats_raw:
            continue
        cats = cats_raw.split()
        if wanted and not any(c.split(".")[0] in wanted for c in cats):
            continue

        authors_els = arxiv_el.findall("arxiv:authors/arxiv:author", NS)
        author_parts: list[str] = []
        for a in authors_els:
            fn = a.findtext("arxiv:forenames", default="", namespaces=NS).strip()
            kn = a.findtext("arxiv:keyname", default="", namespaces=NS).strip()
            author_parts.append(f"{fn} {kn}".strip())
        authors_str = ", ".join(author_parts)

        created_raw = txt("created")
        datestamp = header.findtext("oai:datestamp", default="", namespaces=NS).strip() if header is not None else ""
        pub_raw = created_raw or datestamp
        pub_date: date | None
        try:
            pub_date = datetime.strptime(pub_raw, "%Y-%m-%d").date()
        except ValueError:
            pub_date = None

        records.append(
            HarvestRecord(
                arxiv_id=arxiv_id,
                title=txt("title").replace("\n", " "),
                abstract=txt("abstract").replace("\n", " "),
                authors=authors_str,
                categories=cats,
                publication_date=pub_date,
            )
        )

    rt_el = list_records.find("oai:resumptionToken", NS)
    resumption_token = rt_el.text.strip() if rt_el is not None and rt_el.text else None
    return records, resumption_token
