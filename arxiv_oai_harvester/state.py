"""Progress state persistence (JSON file)."""

from __future__ import annotations

import json
import os
from typing import Any


class StateStore:
    """JSON-backed progress state for resumable harvests."""

    def __init__(self, path: str) -> None:
        self.path = path

    def load(self) -> dict[str, Any]:
        if not os.path.exists(self.path):
            return {"completed_weeks": [], "total_inserted": 0}
        try:
            with open(self.path) as f:
                state = json.load(f)
        except Exception:
            return {"completed_weeks": [], "total_inserted": 0}
        state.setdefault("completed_weeks", [])
        state.setdefault("total_inserted", 0)
        return state

    def save(self, state: dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f, indent=2)
        os.replace(tmp, self.path)

    def reset(self) -> None:
        if os.path.exists(self.path):
            os.unlink(self.path)
