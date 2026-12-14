import json

from test_evidence import EXAMPLE

import faultline.cli as cli


def test_inspect_cli_no_backend(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("inspection must not create a model backend")

    monkeypatch.setattr(cli, "ClaudeBackend", forbidden)
    args = cli.parser().parse_args(
        [str(EXAMPLE / "bundle.json"), "--inspect", "--service", "checkout"]
    )
    cli.execute(args)
    output = json.loads(capsys.readouterr().out)
    assert output["services"] == {"checkout": 5}


def test_nested_error_messages():
    error = ExceptionGroup(
        "outer", [ValueError("first"), ExceptionGroup("inner", [RuntimeError("second")])]
    )
    assert cli.describe_error(error) == ["ValueError: first", "RuntimeError: second"]
