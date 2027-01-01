from pathlib import Path

from typer.testing import CliRunner

from slacheck import __version__
from slacheck.cli import app

ROOT = Path(__file__).resolve().parents[1]


def test_version_flag_matches_pyproject_and_changelog():
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip() == f"slacheck {__version__}"
    assert f'version = "{__version__}"' in (ROOT / "pyproject.toml").read_text()
    assert f"## {__version__}\n" in (ROOT / "CHANGELOG.md").read_text()
