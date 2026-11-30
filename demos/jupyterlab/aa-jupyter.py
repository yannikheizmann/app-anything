"""app-anything host wrapper for the JupyterLab server.

Reads the app-anything runtime contract environment (PORT, HOST, APP_TOKEN,
APP_DATA_DIR, APP_PARENT_PID), points every writable Jupyter directory into
APP_DATA_DIR so the sandboxed run stays inside it, disables token auth for
the demo, launches JupyterLab on the assigned loopback port and shuts the
server down when the host closes stdin, sends SIGTERM or the supervisor
goes away.
"""

import os
import select
import shutil
import signal
import subprocess
import sys
import venv
from pathlib import Path

_JUPYTER_DIRS = (
    ("JUPYTER_CONFIG_DIR", "jupyter/config"),
    ("JUPYTER_DATA_DIR", "jupyter/data"),
    ("JUPYTER_RUNTIME_DIR", "jupyter/runtime"),
    ("IPYTHONDIR", "ipython"),
    ("MPLCONFIGDIR", "matplotlib"),
)


def _parent_gone(parent_pid: int | None) -> bool:
    if parent_pid is None:
        return False
    try:
        os.kill(parent_pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        # EPERM means the process exists but belongs to another user.
        return False
    return False


def _python_in(venv_dir: Path) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _jupyter_interpreter(data_dir: Path) -> str:
    """Return an interpreter that can run `-m jupyterlab`.

    Under app-anything's own supervision the provider already runs this
    script with a venv python that has jupyterlab installed — use it. Inside
    a desktop .app the runner only guarantees a plain host python3, so the
    first start builds a private venv under APP_DATA_DIR from the bundled
    requirements.txt and every later start reuses it.
    """
    probe = subprocess.run(
        [sys.executable, "-c", "import jupyterlab"],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if probe.returncode == 0:
        return sys.executable
    venv_dir = data_dir / "runtime-venv"
    if not (_python_in(venv_dir).is_file() and (venv_dir / ".aa-installed").is_file()):
        print("aa-jupyter: first run — installing jupyterlab into the app's data dir", flush=True)
        building = data_dir / "runtime-venv.building"
        shutil.rmtree(building, ignore_errors=True)
        venv.EnvBuilder(symlinks=os.name != "nt", with_pip=True).create(building)
        pip = building / ("Scripts" / "pip.exe" if os.name == "nt" else "bin" / "pip")
        requirements = Path(__file__).resolve().parent / "requirements.txt"
        subprocess.run(
            [str(pip), "install", "--disable-pip-version-check", "--no-input", "--requirement", str(requirements)],
            check=True,
        )
        shutil.rmtree(venv_dir, ignore_errors=True)
        building.rename(venv_dir)
        (venv_dir / ".aa-installed").touch()
    return str(_python_in(venv_dir))


def main() -> int:
    port = os.environ.get("PORT", "8888")
    host = os.environ.get("HOST", "127.0.0.1")
    data_dir = Path(os.environ.get("APP_DATA_DIR") or Path.cwd() / "app-data").resolve()
    data_dir.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    interpreter = _jupyter_interpreter(data_dir)
    # `python -m jupyter <cmd>` would dispatch via PATH lookup and could exec a
    # foreign jupyter-lab install; run the LabApp in-process and keep our own
    # interpreter's bin dir first on PATH for anything jupyter spawns.
    env["PATH"] = os.path.dirname(interpreter) + os.pathsep + env.get("PATH", "")
    for var, name in _JUPYTER_DIRS:
        target = data_dir / name
        target.mkdir(parents=True, exist_ok=True)
        env[var] = str(target)
    env["JUPYTER_PLATFORM_DIRS"] = "1"

    parent_pid: int | None = None
    raw_pid = os.environ.get("APP_PARENT_PID")
    if raw_pid:
        try:
            parent_pid = int(raw_pid)
        except ValueError:
            parent_pid = None

    # why: npm writes a debug log under $HOME/.npm/_logs on every run and
    # jupyter-lsp shells out to `npm prefix -g` at startup when npm is on
    # PATH — both would break contract B4 (AA302). Disable the LSP probe
    # (the demo ships no language servers) and point npm's state at the
    # data dir in case anything else invokes it.
    env["NPM_CONFIG_CACHE"] = str(data_dir / "npm")

    argv = [
        interpreter,
        "-m",
        "jupyterlab",
        f"--ServerApp.ip={host}",
        f"--ServerApp.port={port}",
        "--ServerApp.port_retries=0",
        "--ServerApp.open_browser=False",
        f"--ServerApp.root_dir={data_dir}",
        "--ServerApp.token=",
        "--LanguageServerApp.autodetect=False",
    ]

    stopping = False

    def _on_sigterm(_signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, _on_sigterm)
    proc = subprocess.Popen(argv, env=env, cwd=str(data_dir), stdin=subprocess.DEVNULL)
    print(f"aa-jupyter: jupyter lab on http://{host}:{port}/lab", file=sys.stderr)

    stdin = sys.stdin if sys.stdin is not None and sys.stdin.readable() else None
    try:
        while not stopping and proc.poll() is None:
            if _parent_gone(parent_pid):
                break
            if stdin is None:
                break
            try:
                ready, _, _ = select.select([stdin], [], [], 0.5)
            except (InterruptedError, ValueError, OSError):
                break
            if ready and not stdin.read():
                break
    except KeyboardInterrupt:
        pass

    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(10)
    return proc.returncode if proc.returncode is not None else 0


if __name__ == "__main__":
    sys.exit(main())
