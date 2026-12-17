"""Tests for the JupyterConsoleApp"""

# Copyright (c) Jupyter Development Team.
# Distributed under the terms of the Modified BSD License.
import os
from unittest.mock import Mock

import pytest
from jupyter_core.application import JupyterApp

from jupyter_client.connect import write_connection_file
from jupyter_client.consoleapp import JupyterConsoleApp
from jupyter_client.manager import start_new_kernel


class MockConsoleApp(JupyterConsoleApp, JupyterApp):  # type:ignore
    pass


def test_console_app_no_existing():
    app = MockConsoleApp()
    app.initialize([])


def test_console_app_existing(tmp_path):
    km, kc = start_new_kernel()
    cf = kc.connection_file
    app = MockConsoleApp(connection_file=cf, existing=cf)
    app.initialize([])
    kc.stop_channels()
    km.shutdown_kernel()


def test_console_app_ssh(tmp_path):
    km, kc = start_new_kernel()
    cf = kc.connection_file
    os.chdir(tmp_path)
    app = MockConsoleApp(
        connection_file=cf, existing=cf, sshserver="does_not_exist", sshkey="test_console_app"
    )
    with pytest.raises(SystemExit):
        app.initialize([])
    kc.stop_channels()
    km.shutdown_kernel()


@pytest.mark.parametrize("key", [None, "custom-key"])
def test_console_app_forwards_optional_ssh_key(tmp_path, monkeypatch, key):
    cf, _ = write_connection_file(str(tmp_path / "kernel.json"))
    app = MockConsoleApp(connection_file=cf, existing=cf, sshserver="kernel.example")
    if key is not None:
        app.sshkey = key
    tunnel = Mock(return_value=(1, 2, 3, 4, 5))
    monkeypatch.setattr("jupyter_client.consoleapp.tunnel_to_kernel", tunnel)

    app.init_ssh()

    assert tunnel.call_args.args[1:] == ("kernel.example", key)
