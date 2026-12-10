"""`make setup` recipes, run for real against stub tools (#303).

Each test gets a throwaway HOME and a PATH of stub tools plus /usr/bin and /bin only, so no real
uv, npm, claude or lychee is reached and nothing is downloaded. Stubs append their argv to a log.
"""

import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MAKE = shutil.which("make")

STUB = """#!/bin/sh
echo "{name} $*" >> "$STUB_LOG"
[ "$1" = "--version" ] && echo "{name} 0.0.0-stub"
exit 0
"""

# Writes the file named after -o from $STUB_CURL_BODY, or fails with $STUB_CURL_RC.
CURL = """#!/bin/sh
echo "curl $*" >> "$STUB_LOG"
[ -n "$STUB_CURL_RC" ] && exit "$STUB_CURL_RC"
out=""
while [ $# -gt 0 ]; do
  [ "$1" = "-o" ] && out="$2"
  shift
done
[ -n "$out" ] && cp "$STUB_CURL_BODY" "$out"
exit 0
"""


def _write_exec(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class Env:
    def __init__(self, tmp_path: Path, tools: tuple[str, ...]):
        self.tmp = tmp_path
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.stubs = tmp_path / "stubs"
        self.stubs.mkdir()
        self.log = tmp_path / "stub.log"
        self.log.touch()
        self.tmpdir = tmp_path / "tmpdir"
        self.tmpdir.mkdir()
        for name in tools:
            _write_exec(self.stubs / name, STUB.format(name=name))
        _write_exec(self.stubs / "curl", CURL)
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{self.stubs}:/usr/bin:/bin",
            "STUB_LOG": str(self.log),
            "TMPDIR": str(self.tmpdir),
        }

    def installer(self, body: str) -> str:
        """Stage the file the curl stub serves; return its sha256."""
        path = self.tmp / "installer.sh"
        path.write_text(body)
        self.env["STUB_CURL_BODY"] = str(path)
        return subprocess.run(  # noqa: S603
            ["/usr/bin/sha256sum", str(path)], capture_output=True, text=True, check=True
        ).stdout.split()[0]

    def make(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            [MAKE, "--no-print-directory", "-C", str(ROOT), *args],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def calls(self, tool: str) -> list[str]:
        return [line for line in self.log.read_text().splitlines() if line.startswith(f"{tool} ")]


ALL_TOOLS = ("uv", "claude", "npm", "markdownlint-cli2", "lychee")
# The fake uv installer: slow enough that a racing `uv sync` under -j finds no uv yet.
UV_INSTALLER = """#!/bin/sh
sleep 1
mkdir -p "$HOME/.local/bin"
cp "{stub}" "$HOME/.local/bin/uv"
"""

pytestmark = pytest.mark.skipif(MAKE is None, reason="make not installed")


def test_dry_run_runs_no_tool(tmp_path: Path) -> None:
    env = Env(tmp_path, ALL_TOOLS)
    r = env.make("-n", "setup")
    assert r.returncode == 0, r.stderr
    assert env.log.read_text() == ""


def test_parallel_setup_installs_uv_before_one_frozen_sync(tmp_path: Path) -> None:
    env = Env(tmp_path, ("claude", "npm", "markdownlint-cli2", "lychee"))
    uv_stub = tmp_path / "uv-stub"
    _write_exec(uv_stub, STUB.format(name="uv"))
    digest = env.installer(UV_INSTALLER.format(stub=uv_stub))
    r = env.make("-j4", "setup", f"UV_INSTALLER_SHA256={digest}")
    assert r.returncode == 0, r.stdout + r.stderr
    assert [c for c in env.calls("uv") if " sync" in c] == ["uv sync --frozen"]


def test_uv_installer_with_wrong_checksum_never_runs(tmp_path: Path) -> None:
    env = Env(tmp_path, ())
    marker = tmp_path / "installer.ran"
    env.installer(f'#!/bin/sh\ntouch "{marker}"\n')
    r = env.make("setup_uv")
    assert r.returncode != 0
    assert not marker.exists()


def test_failed_lychee_download_leaves_no_temp_dir(tmp_path: Path) -> None:
    env = Env(tmp_path, ())
    env.env["STUB_CURL_RC"] = "22"
    r = env.make("setup_lychee")
    assert r.returncode != 0
    assert list(env.tmpdir.iterdir()) == []
