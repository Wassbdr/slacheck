"""The README example is run as written, so its output cannot go stale."""

import re
from pathlib import Path

from typer.testing import CliRunner

from slacheck.cli import app

README = (Path(__file__).resolve().parents[1] / "README.md").read_text()


def test_readme_example_prints_what_the_readme_shows(tmp_path):
    topology = re.search(r"```yaml\n# topology\.yaml\n(.*?)```", README, re.S)
    session = re.search(r"```text\n\$ slacheck check topology\.yaml (.*?)\n(.*?)```", README, re.S)
    assert topology and session
    path = tmp_path / "topology.yaml"
    path.write_text(topology[1])
    result = CliRunner().invoke(app, ["check", str(path), *session[1].split()])
    assert result.exit_code == 1
    assert result.stdout == session[2]


def test_readme_first_command_gives_the_announced_repair():
    shop = Path(__file__).resolve().parents[1] / "examples/shop.yaml"
    result = CliRunner().invoke(app, ["check", str(shop), "--slo", "99.94"])
    repair = "payment: 99.95% -> 99.975% (+0.025 points)"
    assert result.exit_code == 1 and repair in result.stdout and repair in README
    assert "Achievable: 99.915%" in result.stdout and "99.915%" in README
