"""Fingerprint explicit local source files, compare to a previously saved inventory."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


def inventory(root: Path, files: list[str]) -> dict:
    root = root.resolve(strict=True)
    result = {}
    for name in files:
        path = (root / name).resolve(strict=True)
        rel = path.relative_to(root).as_posix()
        if not path.is_file() or rel in result:
            raise ValueError(f"Duplicate or invalid source {name}")
        with path.open("rb") as f:
            result[rel] = {
                "bytes": path.stat().st_size,
                "sha256": hashlib.file_digest(f, "sha256").hexdigest(),
            }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("files", nargs="*")
    p.add_argument("--check", type=Path)
    a = p.parse_args()
    if bool(a.files) == bool(a.check):
        p.error("Choose files or --check")
    try:
        if a.check:
            old = json.loads(a.check.read_text(encoding="utf-8"))
            if not isinstance(old, dict) or not old:
                raise ValueError("Empty or invalid inventory")
            new = inventory(a.root, list(old))
            changed = [k for k in old if old[k] != new.get(k)]
            print(
                json.dumps(
                    {"changed": changed, "checked": len(old)}, ensure_ascii=False
                )
            )
            sys.exit(int(bool(changed)))
        print(
            json.dumps(
                inventory(a.root, a.files), sort_keys=True, indent=2, ensure_ascii=False
            )
        )
    except (ValueError, OSError) as e:
        p.error(str(e))
