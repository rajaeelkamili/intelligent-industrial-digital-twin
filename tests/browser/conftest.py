"""A real server on a free port, one per test: these tests move machines and plan stops."""

import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _serve(**env):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    clean = {k: v for k, v in os.environ.items() if not (k.startswith("NEXUS_") and k.endswith("_KEY"))}
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env={**clean, **env},
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(240):
        try:
            urllib.request.urlopen(f"{url}/api/health", timeout=1).close()
            return process, url
        except OSError:
            if process.poll() is not None:
                break
            time.sleep(0.5)
    process.kill()
    raise RuntimeError("the server did not start")


@pytest.fixture(scope="module")
def server():
    process, url = _serve()
    yield url
    process.terminate()
    process.wait()


@pytest.fixture(scope="module")
def locked_server():
    process, url = _serve(NEXUS_API_KEY="admin-key-for-tests", NEXUS_VIEWER_KEY="viewer-key-for-tests")
    yield url
    process.terminate()
    process.wait()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """NEXUS_CHROMIUM points to a browser that is already installed."""
    path = os.environ.get("NEXUS_CHROMIUM")
    return {**browser_type_launch_args, **({"executable_path": path} if path else {})}


@pytest.fixture(autouse=True)
def no_script_error(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield
    assert errors == []
