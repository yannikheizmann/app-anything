"""Diagnose backend startup on a loaded CI runner.

Spawns the conformance well_behaved backend in several spawn variants and
measures, with timestamps: spawn to bind, bind to a raw-socket GET answer,
and bind to a urllib GET answer, plus ps samples of the backend while it
stalls.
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
REQUIREMENTS = REPO / "conformance" / "host" / "backends" / "requirements.txt"


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", flush=True)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def spawn(work: Path, sandbox: bool, new_session: bool) -> tuple[subprocess.Popen, int]:
    port = free_port()
    env = dict(os.environ)
    if sandbox:
        home = work / "home"
        home.mkdir(exist_ok=True)
        env["HOME"] = str(home)
        env["USERPROFILE"] = str(home)
        env["XDG_CONFIG_HOME"] = str(home / ".config")
        env["XDG_CACHE_HOME"] = str(home / ".cache")
        env["XDG_DATA_HOME"] = str(home / ".local" / "share")
        (work / "tmp").mkdir(exist_ok=True)
        env["TMPDIR"] = str(work / "tmp")
        env["PATH"] = str(work / "bin") + os.pathsep + env.get("PATH", "")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PORT"] = str(port)
    env["APP_HOST"] = "127.0.0.1"
    env["APP_DATA_DIR"] = str(work / "data")
    env["APP_TOKEN"] = "debug-token"
    (work / "data").mkdir(exist_ok=True)
    proc = subprocess.Popen(
        [sys.executable, str(BACKEND)],
        cwd=work,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=new_session,
    )
    return proc, port


def ps_sample(pid: int) -> str:
    try:
        out = subprocess.run(
            ["ps", "-o", "state,pcpu,cputime,pri,nice", "-p", str(pid), "-c"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return " ".join(out.stdout.split("\n")[-1].split()) or "?"
    except Exception as error:  # noqa: BLE001 - diagnostics must not die
        return f"ps failed: {error}"


def wait_connect(port: int, budget: float) -> float:
    start = time.monotonic()
    while time.monotonic() - start < budget:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return time.monotonic() - start
        except OSError:
            time.sleep(0.1)
    return -1.0


def raw_get(port: int, budget: float) -> tuple[float, int]:
    start = time.monotonic()
    while time.monotonic() - start < budget:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2.0) as stream:
                stream.sendall(b"GET /healthz HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
                data = b""
                while True:
                    chunk = stream.recv(4096)
                    if not chunk:
                        break
                    data += chunk
            return time.monotonic() - start, int(data.split(b" ", 2)[1])
        except OSError as error:
            log(f"  raw retry after {time.monotonic() - start:.2f}s: {error}")
            time.sleep(0.25)
    return -1.0, 0


def urllib_get(port: int, budget: float) -> tuple[float, str]:
    start = time.monotonic()
    while time.monotonic() - start < budget:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2.0) as response:
                response.read()
            return time.monotonic() - start, "ok"
        except urllib.error.HTTPError as error:
            return time.monotonic() - start, f"status {error.code}"
        except OSError as error:
            log(f"  urllib retry after {time.monotonic() - start:.2f}s: {error}")
            time.sleep(0.25)
    return -1.0, "never"


def run_variant(name: str, sandbox: bool, new_session: bool, work_root: Path) -> None:
    log(f"=== {name} (sandbox={sandbox} new_session={new_session}) ===")
    work = work_root / name.replace(" ", "-")
    work.mkdir(parents=True)
    shutil.copy(BACKEND, work / "well_behaved.py")
    if REQUIREMENTS.is_file():
        shutil.copy(REQUIREMENTS, work / "requirements.txt")
    spawn_time = time.monotonic()
    proc, port = spawn(work, sandbox, new_session)
    try:
        connect = wait_connect(port, 30.0)
        if connect < 0:
            log(f"  NEVER BOUND within 30s; backend dead? returncode={proc.poll()}")
            out, err = proc.communicate(timeout=5)
            log(f"  stdout={out[-500:]!r} stderr={err[-2000:]!r}")
            return
        log(f"  spawn->bind: {connect:.2f}s (ps: {ps_sample(proc.pid)})")
        log("  ps samples while waiting for the first answer:")
        for _ in range(3):
            log(f"    {ps_sample(proc.pid)}")
            time.sleep(1.0)
        raw_seconds, status = raw_get(port, 60.0)
        log(f"  bind->raw answer: {raw_seconds:.2f}s status={status}")
        url_seconds, outcome = urllib_get(port, 60.0)
        log(f"  bind->urllib answer: {url_seconds:.2f}s ({outcome})")
        proc.stdin.close()
        exited = proc.wait(timeout=10)
        log(f"  exit after stdin close: {exited}")
        out = proc.stdout.read().decode("utf-8", "replace") if proc.stdout else ""
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        log(f"  stdout tail: {out[-300:]!r}")
        log(f"  stderr tail: {err[-500:]!r}")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def main() -> None:
    log(f"python: {sys.version}")
    log(f"interpreter: {sys.executable}")
    work_root = Path(tempfile.mkdtemp(prefix="aa-debug-"))
    run_variant("real thing", sandbox=True, new_session=True, work_root=work_root)
    run_variant("plain child", sandbox=False, new_session=False, work_root=work_root)
    run_variant("sandbox only", sandbox=True, new_session=False, work_root=work_root)
    run_variant("session only", sandbox=False, new_session=True, work_root=work_root)
    shutil.rmtree(work_root, ignore_errors=True)


if __name__ == "__main__":
    main()
