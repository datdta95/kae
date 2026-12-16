"""Local deterministic searches over validated library entries."""

from pathlib import Path
import re
from .store import Library


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


def search(
    root: Path,
    kind: str,
    query: str = "",
    category: str | None = None,
    license_id: str | None = None,
    asset: str | None = None,
) -> list[dict]:
    terms = words(query)
    results = []
    for entry in Library(root, "model" if kind == "motion" else kind).entries():
        if asset and entry["id"] != asset:
            continue
        if category and entry.get("category") != category:
            continue
        if license_id and entry.get("license", "").casefold() != license_id.casefold():
            continue
        if kind == "motion":
            for action in sorted(entry["actions"]):
                if all(term in action.casefold() for term in terms):
                    results.append(
                        {
                            "model_id": entry["id"],
                            "action": action,
                            "license": entry["license"],
                            "source_sha256": entry["source_sha256"],
                        }
                    )
        else:
            values = [
                entry.get(key) or ""
                for key in (
                    "id",
                    "name",
                    "category",
                    "author",
                    "license",
                    "format",
                    "description",
                    "language",
                )
            ]
            text = " ".join(
                [
                    *values,
                    *entry.get("actions", []),
                    *entry.get("characters", []),
                    *entry.get("models", []),
                    *entry.get("tags", []),
                ]
            ).casefold()
            if all(term in text for term in terms):
                results.append(entry)
    return results
