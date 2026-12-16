import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from shutil import copytree
from threading import Barrier


def test_concurrent_cli_updates_leave_one_winner_in_json_and_catalog(
    tmp_path: Path,
) -> None:
    copytree(Path(__file__).parents[1] / "config", tmp_path / "config")

    def cli(*args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "kae", *args, "--json"],
            cwd=tmp_path,
            input=stdin,
            encoding="utf-8",
            capture_output=True,
            timeout=15,
        )

    created = cli("project", "create", "demo")
    assert created.returncode == 0, created
    original = json.loads(created.stdout)["data"]
    args = (
        "project",
        "update",
        "demo",
        "--id",
        original["project_id"],
        "--revision",
        str(original["revision"]),
    )
    start = Barrier(2, timeout=15)

    def update(title: str) -> tuple[str, subprocess.CompletedProcess[str]]:
        start.wait()
        return title, cli(*args, stdin=json.dumps({"title": title}))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(
            pool.map(update, ["First edit", "Second edit"]),
            key=lambda record: record[1].returncode,
        )

    (winner, success), (_, conflict) = results
    assert (success.returncode, conflict.returncode) == (0, 4), results
    success_response = json.loads(success.stdout)
    conflict_response = json.loads(conflict.stdout)
    assert (
        success_response["contract_version"]
        == conflict_response["contract_version"]
        == "1"
    )
    assert success_response["ok"] is True
    assert conflict_response["ok"] is False
    assert conflict_response["error"]["code"] == "CONFLICT"
    saved = success_response["data"]
    assert saved["title"] == winner

    project_dir = tmp_path / "projects"
    episode = json.loads(
        (project_dir / "demo/episode.json").read_text(encoding="utf-8")
    )
    assert episode == {key: value for key, value in saved.items() if key != "path"}
    assert episode["project_id"] == original["project_id"]
    assert episode["revision"] == original["revision"] + 1

    # Read the catalog before any command has a chance to rebuild it from JSON.
    db = (project_dir / ".catalog.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(db, uri=True)) as conn:
        rows = conn.execute("SELECT name, project_id, title, revision FROM projects")
        assert rows.fetchall() == [
            (episode["name"], episode["project_id"], winner, episode["revision"])
        ]
