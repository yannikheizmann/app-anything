"""Diagnose backend startup on a loaded CI runner: find the lever that lets
inbound loopback connects reach an unsigned interpreter.

Phase 0 dumps firewall/pf state, then each phase probes a fresh backend and
applies one lever, so the first phase that turns connects green names the
fix.
"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "conformance" / "host" / "backends" / "well_behaved.py"


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", flush=True)


def sh(argv: list[str]) -> None:
    log(f"$ {' '.join(argv)}")
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        for line in (out.stdout + out.stderr).strip().splitlines():
            log(f"    {line}")
    except Exception as error:  # noqa: BLE001 - diagnostics must not die
        log(f"    failed: {error}")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def sample_process(pid: int) -> None:
    log(f"  sampling pid {pid} for 3s (where is it frozen?)")
    report = Path(tempfile.mkdtemp(prefix="aa-sample-")) / "sample.txt"
    try:
        out = subprocess.run(
            ["sample", str(pid), "3", "-file", str(report)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        log(f"  sample exit: {out.returncode} {(out.stdout + out.stderr).strip()[:200]!r}")
        if report.is_file():
            for line in report.read_text(errors="replace").splitlines()[:45]:
                log(f"    {line}")
    except Exception as error:  # noqa: BLE001 - diagnostics must not die
        log(f"  sample failed: {error}")


def probe(label: str, interpreter: str, budget: float = 15.0) -> None:
    log(f"--- probe: {label} ---")
    work = Path(tempfile.mkdtemp(prefix="aa-probe-"))
    port = free_port()
    env = dict(os.environ)
    env["PORT"] = str(port)
    env["APP_HOST"] = "127.0.0.1"
    env["APP_DATA_DIR"] = str(work / "data")
    env["APP_TOKEN"] = "debug-token"
    (work / "data").mkdir()
    proc = subprocess.Popen(  # noqa: S603 - fixed argv, diagnostic tool
        [interpreter, str(BACKEND)],
        cwd=work,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    start = time.monotonic()
    kinds: dict[str, int] = {}
    connected_at: float | None = None
    while time.monotonic() - start < budget:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                connected_at = time.monotonic() - start
                break
        except OSError as error:
            kind = str(error)
            for marker in ("Connection refused", "timed out", "Time"):
                if marker in kind:
                    kind = marker
                    break
            kinds[kind] = kinds.get(kind, 0) + 1
            time.sleep(0.1)
    if connected_at is None:
        log(f"  connect NEVER succeeded in {budget}s; attempt kinds: {kinds}")
        log(f"  ps state: {_ps_state(proc.pid)}")
        sample_process(proc.pid)
    else:
        log(f"  connected after {connected_at:.2f}s; earlier attempt kinds: {kinds}")
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=5.0) as response:
                response.read()
            log(f"  urllib GET answered in {time.monotonic() - t0:.2f}s")
        except OSError as error:
            log(f"  urllib GET failed: {error}")
    if proc.poll() is None:
        proc.stdin.close()
        try:
            proc.wait(timeout=10)
            log(f"  backend exited {proc.returncode} after stdin close")
        except subprocess.TimeoutExpired:
            proc.kill()
            log("  backend ignored stdin close; killed")
    out = proc.stdout.read().decode("utf-8", "replace") if proc.stdout else ""
    err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
    log(f"  stdout: {out[-200:]!r}")
    log(f"  stderr: {err[-300:]!r}")
    shutil.rmtree(work, ignore_errors=True)


def _ps_state(pid: int) -> str:
    try:
        out = subprocess.run(
            ["ps", "-o", "state,pcpu,cputime", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return " ".join(out.stdout.split("\n")[-1].split()) or "?"
    except Exception as error:  # noqa: BLE001 - diagnostics must not die
        return f"ps failed: {error}"


def main() -> None:
    log(f"python: {sys.version}")
    log(f"interpreter: {sys.executable} -> {os.path.realpath(sys.executable)}")
    for candidate in ("/usr/bin/python3", "/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13"):
        if Path(candidate).is_file():
            out = subprocess.run([candidate, "--version"], capture_output=True, text=True, timeout=10)
            log(f"available: {candidate} ({out.stdout.strip()}{out.stderr.strip()})")

    log("=== phase 0: firewall and pf state ===")
    sh(["sudo", "/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"])
    sh(["sudo", "/usr/libexec/ApplicationFirewall/socketfilterfw", "--getblockall"])
    sh(["sudo", "/usr/libexec/ApplicationFirewall/socketfilterfw", "--getstealthmode"])
    sh(["sudo", "pfctl", "-s", "info"])

    probe("the interpreter the tests legs use", sys.executable)
    probe("/usr/bin/python3, the one the rust probe spawns", "/usr/bin/python3")

    log("=== a uv-managed standalone python, if one exists ===")
    try:
        find = subprocess.run(
            ["uv", "python", "find", "3.12"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        managed = find.stdout.strip()
        log(f"uv python find 3.12: {managed!r} {find.stderr.strip()[:200]!r}")
        if managed and Path(managed).is_file():
            probe("uv-managed python 3.12", managed)
    except Exception as error:  # noqa: BLE001 - diagnostics must not die
        log(f"uv python find failed: {error}")

    log("=== lever 1: disable the application firewall ===")
    sh(["sudo", "/usr/libexec/ApplicationFirewall/socketfilterfw", "--setglobalstate", "off"])
    sh(["sudo", "/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"])
    probe("after --setglobalstate off", sys.executable)

    log("=== lever 4: disable the packet filter ===")
    sh(["sudo", "pfctl", "-d"])
    probe("after pfctl -d", sys.executable)

    log("=== done ===")


if __name__ == "__main__":
    main()
