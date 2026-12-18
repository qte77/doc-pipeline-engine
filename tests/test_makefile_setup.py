"""`make setup` and `make docs_contracts` recipes, run for real against stub tools (#303, #311).

Each test gets a throwaway HOME and a PATH of stub tools plus a sandbox bin directory that links
only the system tools the recipes need, so no real uv, npm, claude or lychee is reached even on a
host that has them in /usr/bin, and nothing is downloaded. Stubs append their argv to a log.
"""

import hashlib
import io
import shutil
import stat
import subprocess
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MAKE = shutil.which("make")
# System tools the setup recipes and the stub installers call. sha256sum is left out on request.
SYSTEM_TOOLS = ("sh", "mktemp", "rm", "mkdir", "cp", "sleep", "touch", "tar", "gzip", "install")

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

# An npm whose global install of the Claude Code package puts a claude stub on PATH.
NPM = """#!/bin/sh
echo "npm $*" >> "$STUB_LOG"
mkdir -p "$HOME/.local/bin"
cp "{claude}" "$HOME/.local/bin/claude"
exit 0
"""


def _write_exec(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Env:
    def __init__(self, tmp_path: Path, tools: tuple[str, ...], sha256sum: bool = True):
        self.tmp = tmp_path
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.stubs = tmp_path / "stubs"
        self.stubs.mkdir()
        self.sysbin = tmp_path / "sysbin"
        self.sysbin.mkdir()
        for name in SYSTEM_TOOLS + (("sha256sum",) if sha256sum else ()):
            real = shutil.which(name)
            assert real, f"{name} is needed by the setup tests"
            (self.sysbin / name).symlink_to(real)
        self.log = tmp_path / "stub.log"
        self.log.touch()
        self.tmpdir = tmp_path / "tmpdir"
        self.tmpdir.mkdir()
        for name in tools:
            _write_exec(self.stubs / name, STUB.format(name=name))
        _write_exec(self.stubs / "curl", CURL)
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{self.stubs}:{self.sysbin}",
            "STUB_LOG": str(self.log),
            "TMPDIR": str(self.tmpdir),
        }

    def serve(self, path: Path) -> str:
        """Make the curl stub serve this file; return its sha256."""
        self.env["STUB_CURL_BODY"] = str(path)
        return _sha256(path)

    def installer(self, body: str) -> str:
        """Stage an installer script for the curl stub; return its sha256."""
        path = self.tmp / "installer.sh"
        path.write_text(body)
        return self.serve(path)

    def lychee_tarball(self) -> str:
        """Stage a tarball laid out like lychee's release asset; return its sha256."""
        path = self.tmp / "lychee.tar.gz"
        body = STUB.format(name="lychee").encode()
        with tarfile.open(path, "w:gz") as tar:
            info = tarfile.TarInfo("lychee-x86_64-unknown-linux-gnu/lychee")
            info.size = len(body)
            info.mode = 0o755
            tar.addfile(info, io.BytesIO(body))
        return self.serve(path)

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


def _makefile_value(name: str) -> str:
    for line in (ROOT / "Makefile").read_text().splitlines():
        if line.startswith(f"{name} :="):
            return line.split(":=", 1)[1].strip()
    raise AssertionError(f"{name} not set in the Makefile")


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


def test_missing_sha256sum_stops_with_a_hint(tmp_path: Path) -> None:
    env = Env(tmp_path, (), sha256sum=False)
    marker = tmp_path / "installer.ran"
    digest = env.installer(f'#!/bin/sh\ntouch "{marker}"\n')
    r = env.make("setup_uv", f"UV_INSTALLER_SHA256={digest}")
    assert r.returncode != 0
    assert not marker.exists()
    assert "GNU sha256sum" in r.stderr


def test_failed_lychee_download_leaves_no_temp_dir(tmp_path: Path) -> None:
    env = Env(tmp_path, ())
    env.env["STUB_CURL_RC"] = "22"
    r = env.make("setup_lychee")
    assert r.returncode != 0
    assert list(env.tmpdir.iterdir()) == []


def test_lychee_comes_from_the_pinned_release_and_digest(tmp_path: Path) -> None:
    env = Env(tmp_path, ())
    digest = env.lychee_tarball()
    r = env.make("setup_lychee", f"LYCHEE_SHA256={digest}")
    assert r.returncode == 0, r.stdout + r.stderr
    version = _makefile_value("LYCHEE_VERSION")
    [call] = env.calls("curl")
    assert f"/releases/download/lychee-v{version}/" in call
    assert "/latest/" not in call
    assert (env.home / ".local/bin/lychee").exists()


def test_lychee_with_wrong_checksum_is_never_installed(tmp_path: Path) -> None:
    env = Env(tmp_path, ())
    env.lychee_tarball()
    r = env.make("setup_lychee")
    assert r.returncode != 0
    assert not (env.home / ".local/bin/lychee").exists()
    assert list(env.tmpdir.iterdir()) == []


def test_claude_code_is_a_pinned_npm_install_not_a_piped_script(tmp_path: Path) -> None:
    env = Env(tmp_path, ())
    claude_stub = tmp_path / "claude-stub"
    _write_exec(claude_stub, STUB.format(name="claude"))
    _write_exec(env.stubs / "npm", NPM.format(claude=claude_stub))
    r = env.make("setup_claude_code")
    assert r.returncode == 0, r.stdout + r.stderr
    version = _makefile_value("CLAUDE_CODE_VERSION")
    assert env.calls("npm") == [f"npm install -gs @anthropic-ai/claude-code@{version}"]
    assert env.calls("curl") == []


def test_docs_contracts_fails_when_the_generator_fails(tmp_path: Path) -> None:
    # The git stub reports no drift, as after a generator that stopped before writing the file.
    env = Env(tmp_path, ("git",))
    _write_exec(env.stubs / "uv", "#!/bin/sh\nexit 1\n")
    r = env.make("docs_contracts")
    assert r.returncode != 0
