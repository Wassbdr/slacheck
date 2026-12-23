"""Bad files, missing keys and a dead server end in a sentence, not in a traceback."""

import pytest
from typer.testing import CliRunner

from slacheck.cli import app
from slacheck.datadog import source

runner = CliRunner()
BROKEN = b"entrypoint: a\ncomponents: [\n  - name: a\n"
BINARY = b"\xff\xfe\x00\x01"


def flat(result):
    return " ".join(result.output.replace("│", " ").split())


@pytest.mark.parametrize("content, message", [
    (BROKEN, "fix the YAML syntax in"), (BINARY, "is not a UTF-8 text file"),
])
@pytest.mark.parametrize("command", [
    ["check", "FILE", "--slo", "99"], ["check", "FILE", "--method", "v2"],
    ["export", "FILE", "--format", "sloth", "--output", "out"],
])
def test_a_bad_topology_file(tmp_path, monkeypatch, command, content, message):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "FILE").write_bytes(content)
    result = runner.invoke(app, command)
    assert result.exit_code == 2
    assert message in flat(result)
    if content is BROKEN:
        assert "line 3" in flat(result)


def test_an_empty_file_says_what_is_missing(tmp_path):
    path = tmp_path / "t.yaml"
    path.write_text("")
    for extra in ([], ["--method", "v2"]):
        result = runner.invoke(app, ["check", str(path), "--slo", "99", *extra])
        assert result.exit_code == 2 and "NoneType" not in result.output


def test_a_trace_that_is_not_json(tmp_path):
    path = tmp_path / "trace.json"
    path.write_text("not json")
    result = runner.invoke(app, ["import-trace", str(path), "--source", "otlp"])
    assert result.exit_code == 2 and "is not valid JSON, see line 1" in flat(result)


@pytest.mark.parametrize("command", [
    ["record", "--out", "out"], ["publish", "--entrypoint", "x"],
    ["analyze", "--source", "live", "--entrypoint", "x"],
])
def test_datadog_commands_without_keys(tmp_path, monkeypatch, command):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DD_API_KEY", raising=False)
    monkeypatch.delenv("DD_APP_KEY", raising=False)
    result = runner.invoke(app, command)
    assert result.exit_code == 2
    assert result.output.startswith("Error: ") and result.output.count("\n") == 1
    assert "DD_API_KEY" in result.output
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("module, known", [("urllib3.exceptions", True), ("elsewhere", False)])
def test_only_known_failures_are_shortened(monkeypatch, module, known):
    failure = type("MaxRetryError", (Exception,), {"__module__": module})

    def broken(*args, **kwargs):
        raise failure("no route to host")

    monkeypatch.setattr(source, "get_source", broken)
    result = runner.invoke(app, ["analyze", "--entrypoint", "x"])
    if known:
        assert result.exit_code == 2 and "the Datadog request failed: no route" in result.output
    else:
        assert isinstance(result.exception, failure)
