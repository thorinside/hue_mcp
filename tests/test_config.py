"""Exercise startup with synthetic configuration only."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from hue_mcp.config import HueConfig


@pytest.mark.parametrize("value", [None, "", "  "])
def test_cli_rejects_missing_key(value, tmp_path):
    env = dict(os.environ, PYTHON_DOTENV_DISABLED="1")
    env.pop("HUE_USERNAME", None)
    if value is not None:
        env["HUE_USERNAME"] = value

    result = subprocess.run(
        [sys.executable, "-m", "hue_mcp"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert result.returncode != 0
    assert "Missing Hue configuration: HUE_USERNAME." in result.stderr


def test_cli_loads_local_dotenv(tmp_path):
    (tmp_path / ".env").write_text(
        "HUE_BRIDGE_IP=192.0.2.20\nHUE_USERNAME=another-test-key\n",
        encoding="utf-8",
    )
    source = Path(__file__).resolve().parents[1] / "src" / "hue_mcp"
    shutil.copytree(source, tmp_path / "hue_mcp")
    env = dict(os.environ, PYTHONPATH=str(tmp_path))
    for name in ("HUE_BRIDGE_IP", "HUE_USERNAME", "PYTHON_DOTENV_DISABLED"):
        env.pop(name, None)

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
import runpy
from unittest.mock import AsyncMock, patch

from hue_mcp import server
assert server.config.bridge_ip == "192.0.2.20"
assert server.config.username == "another-test-key"
with patch.object(server, "test_bridge_connection", new_callable=AsyncMock), \
     patch.object(server.mcp, "run") as run:
    runpy.run_module("hue_mcp", run_name="__main__")
    run.assert_called_once()
""",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_requires_bridge_ip(monkeypatch):
    monkeypatch.delenv("HUE_BRIDGE_IP")

    with pytest.raises(RuntimeError, match="Missing Hue configuration: HUE_BRIDGE_IP"):
        HueConfig.from_env()


@pytest.mark.parametrize(
    "key", ["bad-key", "INSERT_USERNAME_HERE", "your_username_here"]
)
def test_invalid_key_not_logged(monkeypatch, key):
    monkeypatch.setenv("HUE_USERNAME", key)

    with pytest.raises(ValueError, match="HUE_USERNAME") as exc:
        HueConfig.from_env()

    assert key not in str(exc.value)


def test_key_hidden_from_config_repr():
    config = HueConfig.from_env()
    assert config.username not in repr(config)
