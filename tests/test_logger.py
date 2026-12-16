import logging
import re
from pathlib import Path

import pytest

from kae.core.logger import close_logging, configure_logging


def test_logs_to_stderr_and_file_with_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    logger = configure_logging(tmp_path, "INFO")
    try:
        module = logger.getChild("registry")
        module.debug("discarded debug")
        module.info("Bắt đầu")
        try:
            raise ValueError("failure")
        except ValueError:
            module.exception("module failed")
    finally:
        close_logging(logger)
    captured = capsys.readouterr()
    assert captured.out == ""
    log = (tmp_path / "logs" / "kae.log").read_text(encoding="utf-8")
    assert captured.err == log
    assert re.search(
        r"\d{4}-\d{2}-\d{2} .+ INFO kae\.engine\.\d+\.registry Bắt đầu", log
    )
    assert "Traceback (most recent call last)" in log
    assert "ValueError: failure" in log
    assert "discarded debug" not in log


def test_owned_handlers_close_independently(tmp_path: Path) -> None:
    first = configure_logging(tmp_path / "first", "DEBUG")
    second = configure_logging(tmp_path / "second", "WARNING")
    file_handler = next(h for h in first.handlers if isinstance(h, logging.FileHandler))
    try:
        close_logging(first)
        close_logging(first)
        assert first.handlers == []
        assert file_handler.stream is None
        assert len(second.handlers) == 2
        assert second.level == logging.WARNING
    finally:
        close_logging(second)
