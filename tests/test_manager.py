"""Tests for KernelManager"""

# Copyright (c) Jupyter Development Team.
# Distributed under the terms of the Modified BSD License.
import asyncio
import os
import tempfile
from unittest import mock

import pytest
import zmq

from jupyter_client.kernelspec import KernelSpec
from jupyter_client.manager import AsyncKernelManager, KernelManager


@pytest.mark.skipif(not zmq.has("ipc"), reason="IPC transport is unavailable")
@pytest.mark.parametrize("connection_file", ["", "kernel.json"])
def test_ipc_kernel_with_different_cwd(tmp_path, monkeypatch, connection_file):
    kernel_cwd = tmp_path / "notebook"
    kernel_cwd.mkdir()
    monkeypatch.chdir(tmp_path)
    km = KernelManager(transport="ipc", connection_file=connection_file)

    km.start_kernel(cwd=kernel_cwd)
    try:
        kc = km.client()
        kc.start_channels()
        try:
            kc.wait_for_ready(timeout=10)
        finally:
            kc.stop_channels()
    finally:
        km.shutdown_kernel(now=True)


def test_connection_file_real_path():
    """Verify realpath is used when formatting connection file"""
    with mock.patch("os.path.realpath") as patched_realpath:
        patched_realpath.return_value = "foobar"
        km = KernelManager(
            connection_file=os.path.join(tempfile.gettempdir(), "kernel-test.json"),
            kernel_name="test_kernel",
        )

        # KernelSpec and launch args have to be mocked as we don't have an actual kernel on disk
        km._kernel_spec = KernelSpec(
            resource_dir="test",
            **{
                "argv": ["python.exe", "-m", "test_kernel", "-f", "{connection_file}"],
                "env": {},
                "display_name": "test_kernel",
                "language": "python",
                "metadata": {},
            },
        )
        km._launch_args = {}
        cmds = km.format_kernel_cmd()
        assert cmds[4] == "foobar"


def test_env_update_launch_args_not_set():
    km = KernelManager()
    km.update_env(env={"A": "A"})


def test_env_update_launch_args_not_dict():
    km = KernelManager()
    km._launch_args = None
    km.update_env(env={"B": "B"})


def test_env_update_launch_args_no_env():
    km = KernelManager()
    km._launch_args = {}
    km.update_env(env={"C": "C"})


def test_env_update_launch_args_env_not_dict():
    km = KernelManager()
    km._launch_args = {"env": None}
    km.update_env(env={"D": "D"})


def test_env_update_launch_args_env_dic():
    km = KernelManager()
    km._launch_args = {"env": {}}
    km.update_env(env={"E": "E"})
    assert km._launch_args["env"]["E"] == "E"


def test_kernel_supports_curve_encryption_from_kernelspec_metadata():
    km = KernelManager(
        connection_file=os.path.join(tempfile.gettempdir(), "kernel-test-support.json"),
        kernel_name="test_kernel",
    )
    km._kernel_spec = KernelSpec(
        resource_dir="test",
        **{
            "argv": ["python", "-m", "test_kernel", "-f", "{connection_file}"],
            "env": {},
            "display_name": "test_kernel",
            "language": "python",
            "metadata": {"supported_encryption": "curve"},
        },
    )

    assert km._kernel_supports_curve_encryption()


def test_client_preserves_curve_key_types():
    km = KernelManager()
    km.curve_publickey = b"A" * 40
    km.curve_secretkey = b"B" * 40

    client = km.client()

    assert client.curve_publickey == km.curve_publickey
    assert client.curve_secretkey == km.curve_secretkey


def test_required_transport_encryption_needs_kernelspec_feature():
    km = AsyncKernelManager(
        connection_file=os.path.join(tempfile.gettempdir(), "kernel-test-required.json"),
        kernel_name="test_kernel",
    )
    km._kernel_spec = KernelSpec(
        resource_dir="test",
        **{
            "argv": ["python", "-m", "test_kernel", "-f", "{connection_file}"],
            "env": {},
            "display_name": "test_kernel",
            "language": "python",
            "metadata": {},
        },
    )
    km.transport_encryption = "required"

    with pytest.raises(RuntimeError, match="supported_encryption"):
        asyncio.run(km._async_pre_start_kernel())
