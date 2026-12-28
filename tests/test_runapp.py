import io
import sys
from subprocess import run
from unittest.mock import MagicMock

import pytest
from traitlets import TraitError
from traitlets.config import Config

from jupyter_client.runapp import OUTPUT_TIMEOUT, RunApp


def test_runapp(tmp_path):
    test_py = tmp_path / "test.py"
    with test_py.open("w") as f:
        f.write("print('hello')")

    p = run(
        [sys.executable, "-m", "jupyter_client.runapp", str(test_py)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert p.stdout.strip() == "hello"


def test_no_such_kernel(tmp_path):
    test_py = tmp_path / "test.py"
    with test_py.open("w") as f:
        f.write("print('hello')")
    kernel_name = "nosuchkernel"
    p = run(
        [sys.executable, "-m", "jupyter_client.runapp", "--kernel", kernel_name, str(test_py)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p.returncode
    assert "Could not find kernel" in p.stderr
    assert kernel_name in p.stderr
    # shouldn't show a traceback
    assert "Traceback" not in p.stderr


def test_output_timeout_default_and_aliases():
    app = RunApp()
    assert app.output_timeout == OUTPUT_TIMEOUT
    assert app.aliases["output-timeout"] == "RunApp.output_timeout"
    assert "output-timeout" in app.frontend_aliases

    app.parse_command_line(["--output-timeout=25", "script.py"])
    assert app.output_timeout == 25.0
    assert app.filenames_to_run == ["script.py"]
    assert app.kernel_argv == ["script.py"]


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--output-timeout=25"], 25.0),
        (["--output-timeout=0.5"], 0.5),
        (["--output-timeout=0"], 0.0),
        (["--output-timeout=None"], None),
        (["--RunApp.output_timeout=None"], None),
        (["--output-timeout", "5", "script.py"], 5.0),
    ],
)
def test_output_timeout_cli(argv, expected):
    app = RunApp()
    app.parse_command_line(argv)
    assert app.output_timeout == expected
    if "script.py" in argv:
        assert app.filenames_to_run == ["script.py"]
        assert app.kernel_argv == ["script.py"]


@pytest.mark.parametrize("value", [0, 30.5, None])
def test_output_timeout_config(value):
    app = RunApp(config=Config({"RunApp": {"output_timeout": value}}))
    assert app.output_timeout == value


@pytest.mark.parametrize("value", [-1, float("inf"), float("nan")])
def test_output_timeout_invalid_trait(value):
    app = RunApp()
    with pytest.raises(TraitError):
        app.output_timeout = value


@pytest.mark.parametrize("raw", ["-1", "inf", "nan", "1e309", "abc"])
def test_output_timeout_invalid_cli(raw):
    app = RunApp()
    with pytest.raises(SystemExit):
        app.parse_command_line([f"--output-timeout={raw}"])


@pytest.mark.parametrize(
    ("use_file", "cli_arg", "expected_timeout"),
    [
        (True, "--output-timeout=42.5", 42.5),
        (False, "--output-timeout=None", None),
    ],
)
def test_start_passes_output_timeout(tmp_path, monkeypatch, use_file, cli_arg, expected_timeout):
    argv = [cli_arg]
    if use_file:
        test_py = tmp_path / "script.py"
        test_py.write_text("print('ok')")
        argv.append(str(test_py))
    else:
        monkeypatch.setattr(sys, "stdin", io.StringIO("print('stdin')"))

    app = RunApp()
    app.parse_command_line(argv)
    app.kernel_client = MagicMock()
    app.kernel_client.execute_interactive.return_value = {"content": {"status": "ok"}}

    app.start()

    app.kernel_client.wait_for_ready.assert_called_once_with(timeout=app.kernel_timeout)
    app.kernel_client.execute_interactive.assert_called_once()
    _, kwargs = app.kernel_client.execute_interactive.call_args
    assert kwargs["timeout"] == expected_timeout


def test_runapp_output_timeout_subprocess(tmp_path):
    slow_py = tmp_path / "slow.py"
    slow_py.write_text("import time\ntime.sleep(0.6)\nprint('done')\n")

    p_timeout = run(
        [sys.executable, "-m", "jupyter_client.runapp", "--output-timeout=0.1", str(slow_py)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert p_timeout.returncode != 0
    assert "Timeout waiting for output" in p_timeout.stderr

    p_none = run(
        [sys.executable, "-m", "jupyter_client.runapp", "--output-timeout=None", str(slow_py)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    assert p_none.stdout.strip() == "done"
