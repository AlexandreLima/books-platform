from typer.testing import CliRunner

from lem.cli import app

runner = CliRunner()


def test_help_lists_all_stages():
    out = runner.invoke(app, ["--help"]).output
    for cmd in ["new", "script", "validate", "approve", "tts", "render", "shorts", "thumbnails", "publish"]:
        assert cmd in out


def test_validate_example():
    result = runner.invoke(app, ["validate", "a-arte-da-guerra"])
    assert result.exit_code == 0, result.output
    assert "Válido" in result.output


def test_stage_blocked_without_approval():
    result = runner.invoke(app, ["tts", "a-arte-da-guerra"])
    assert result.exit_code != 0
    assert isinstance(result.exception, PermissionError)
