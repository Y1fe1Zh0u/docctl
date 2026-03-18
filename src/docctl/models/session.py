"""Session and Snapshot dataclasses with JSON serialization."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal


@dataclass
class Snapshot:
    id: str
    label: str
    type: Literal["auto", "manual"]
    path: str
    created_at: str
    rev_before: int

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "type": self.type,
            "path": self.path,
            "created_at": self.created_at,
            "rev_before": self.rev_before,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Snapshot:
        return cls(**d)


@dataclass
class Manifest:
    session_id: str
    source_path: str
    working_path: str
    created_at: str
    updated_at: str
    rev: int
    snapshots: list[Snapshot] = field(default_factory=list)
    source_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "source_path": self.source_path,
            "working_path": self.working_path,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "rev": self.rev,
            "snapshots": [s.to_dict() for s in self.snapshots],
            "source_hash": self.source_hash,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Manifest:
        snapshots = [Snapshot.from_dict(s) for s in d.get("snapshots", [])]
        return cls(
            session_id=d["session_id"],
            source_path=d["source_path"],
            working_path=d["working_path"],
            created_at=d["created_at"],
            updated_at=d["updated_at"],
            rev=d["rev"],
            snapshots=snapshots,
            source_hash=d.get("source_hash", ""),
        )

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2))

    @classmethod
    def load(cls, path: Path) -> Manifest:
        return cls.from_dict(json.loads(path.read_text()))
