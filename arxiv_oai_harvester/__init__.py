"""arxiv-oai-harvester — bulk arXiv metadata via OAI-PMH with resumable progress."""

from .harvester import Harvester, HarvesterConfig, HarvestRecord, OnRecordsCallback
from .state import StateStore

__all__ = [
    "Harvester",
    "HarvesterConfig",
    "HarvestRecord",
    "OnRecordsCallback",
    "StateStore",
]

__version__ = "0.1.0"
