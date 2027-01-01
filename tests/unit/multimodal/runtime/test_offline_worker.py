"""The shared worker guards, and the two workers that use them.

The guards change a whole process, so every check runs in a child interpreter.
Stdout and stderr are captured to prove that nothing escapes the worker.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import openmed

pytestmark = pytest.mark.skipif(os.name != "posix", reason="workers are POSIX only")

ROOT = Path(openmed.__file__).parents[1]
NOISE = """
def make_noise():
    print("synthetic python stdout", flush=True)
    print("synthetic python stderr", file=sys.stderr, flush=True)
    os.write(1, b"synthetic native stdout")
    os.write(2, b"synthetic native stderr")
"""


def _run(tmp_path, body):
    """Run ``body`` in a child that reports through a file, not its streams."""
    report = tmp_path / "report.json"
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in {"HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"}
    }
    environment["PYTHONPATH"] = str(ROOT)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import json, os, socket, sys\nfrom pathlib import Path\n"
            f"report = Path({str(report)!r})\n{NOISE}\n{body}",
        ],
        capture_output=True,
        env=environment,
        timeout=60,
    )
    return result, json.loads(report.read_text()) if report.exists() else None


def test_guarded_process_refuses_network_and_discards_output(tmp_path):
    result, report = _run(
        tmp_path,
        """
from openmed.multimodal.runtime import offline_worker

class Refused(Exception):
    pass

network = offline_worker.block_network(lambda: Refused("network_disabled"))
offline_worker.force_offline_environment()
offline_worker.silence_output()
make_noise()
client = socket.socket()
calls = {
    "connect": lambda: client.connect(("127.0.0.1", 9)),
    "connect_ex": lambda: client.connect_ex(("127.0.0.1", 9)),
    "create_connection": lambda: socket.create_connection(("127.0.0.1", 9)),
    "getaddrinfo": lambda: socket.getaddrinfo("localhost", 9),
}
outcomes = {}
for name, call in calls.items():
    try:
        call()
    except Exception as error:
        outcomes[name] = [type(error).__name__, str(error), network.attempts]
    else:
        outcomes[name] = "allowed"
report.write_text(json.dumps({
    "outcomes": outcomes,
    "flags": [os.environ[n] for n in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")],
}))
""",
    )

    assert (result.returncode, result.stdout, result.stderr) == (0, b"", b"")
    assert report == {
        "outcomes": {
            "connect": ["Refused", "network_disabled", 1],
            "connect_ex": ["Refused", "network_disabled", 2],
            "create_connection": ["Refused", "network_disabled", 3],
            "getaddrinfo": ["Refused", "network_disabled", 4],
        },
        "flags": ["1", "1"],
    }


def test_hub_offline_mode_reaches_an_already_imported_client(tmp_path):
    pytest.importorskip("huggingface_hub")
    result, report = _run(
        tmp_path,
        """
from huggingface_hub import constants
from openmed.multimodal.runtime import offline_worker

before = constants.HF_HUB_OFFLINE
offline_worker.force_offline_environment()
cached = constants.HF_HUB_OFFLINE
offline_worker.force_hub_offline()
report.write_text(json.dumps([before, cached, constants.HF_HUB_OFFLINE]))
""",
    )

    assert result.returncode == 0, result.stderr
    assert report == [False, False, True]


def test_whisper_worker_runs_guarded(tmp_path):
    # Asset verification is the first step after the guards are installed.
    result, report = _run(
        tmp_path,
        """
from openmed.mlx.models import whisper

class Assets:
    def verify(self):
        make_noise()
        try:
            socket.create_connection(("127.0.0.1", 9))
        except Exception as error:
            outcome = [type(error).__name__, str(error)]
        else:
            outcome = "allowed"
        flags = [os.environ[n] for n in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")]
        report.write_text(json.dumps([outcome, flags]))
        raise RuntimeError("synthetic stop")

class Connection:
    def send_bytes(self, payload):
        assert payload == b'{"failed":true}'

    def close(self):
        pass

whisper._worker(Connection(), Assets())
""",
    )

    assert (result.returncode, result.stdout, result.stderr) == (0, b"", b"")
    assert report == [["WhisperError", "network_disabled"], ["1", "1"]]


def test_diarization_worker_writes_only_its_reply(tmp_path):
    result, _ = _run(
        tmp_path,
        """
from openmed.onnx import _diarization_worker as worker

def run():
    make_noise()
    return {"turns": [], "runtime": "synthetic"}

worker._run = run
worker.main()
""",
    )

    assert (result.returncode, result.stderr) == (0, b"")
    assert json.loads(result.stdout) == {"turns": [], "runtime": "synthetic"}


def test_diarization_script_loads_guards_in_isolated_interpreter(tmp_path):
    # The provider starts this file with ``-I``, where PYTHONPATH is ignored. A
    # missing helper would exit with a traceback; bad input exits silently.
    script = ROOT / "openmed" / "onnx" / "_diarization_worker.py"
    result = subprocess.run(
        [sys.executable, "-I", str(script)],
        input=b"\0\0\0\0",
        capture_output=True,
        cwd=tmp_path,
        timeout=60,
    )

    assert (result.returncode, result.stdout, result.stderr) == (1, b"", b"")
