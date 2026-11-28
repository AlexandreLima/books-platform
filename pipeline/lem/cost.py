"""Registro de custos por etapa em projects/<slug>/cost.json."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from .config import project_dir


def record(slug: str, stage: str, provider: str, usd: float, **details: object) -> None:
    path = project_dir(slug) / "cost.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"entries": []}
    data["entries"].append(
        {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "stage": stage,
            "provider": provider,
            "usd": round(usd, 5),
            **details,
        }
    )
    data["total_usd"] = round(sum(e["usd"] for e in data["entries"]), 4)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
