"""Synthetic 10 ms energy windows for the optional acceptance script."""

import importlib.util
from pathlib import Path

import pytest


def test_film_acceptance_rejects_drift_and_non_silent_splices():
    root = Path(__file__).resolve().parents[1]
    script = root / "scripts/checks/film_acceptance.py"
    if not script.exists():
        script = root / "examples/film_acceptance.py"
    spec = importlib.util.spec_from_file_location("film_acceptance", script)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    reference = [float(i * i % 131) for i in range(300)]
    cycle = reference + [0.0] * 300
    assert check.audio_metrics(reference, cycle * 50)["winning_offset_ms"] == 0
    with pytest.raises(ValueError, match="Cycle 50: offset 20 ms"):
        check.audio_metrics(reference, cycle * 49 + [0.0, 0.0] + cycle[:-2])
    signal = cycle * 50
    signal[400] = 100.0
    with pytest.raises(ValueError, match="unexpected sound"):
        check.audio_metrics(reference, signal)
