import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def test_benchmark_runs_alone_and_scores_only_tools_that_answer(tmp_path):
    results = tmp_path / "benchmarks"
    results.mkdir()
    run = subprocess.run(
        [sys.executable, "-m", "scripts.bench"],
        cwd=tmp_path,
        env={**os.environ, "PATH": "", "PYTHONPATH": str(REPO)},
        capture_output=True, text=True, timeout=60,
    )
    assert run.returncode == 0, run.stderr
    report = (results / "results.md").read_text()
    # Export targets do not compute this answer, so they get no row, not a zero.
    methods = {line.split("|")[1].strip() for line in report.splitlines() if line.startswith("| ")}
    assert not methods & {"Sloth", "Pyrra", "OpenSLO"}
    assert "| slacheck independent | 15/15 | 15/15 | 0 | 369/369 |" in report
    assert "| Hand error budget | 19/19 | 19/19 | 0 | not computed |" in report
