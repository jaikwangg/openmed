"""Reusable guards for disposable offline inference workers.

Call these once, early, inside a dedicated worker process. They change state for
the whole process and are never undone, so they must not run in a host process.
They stop ordinary Python network calls and output; they are not a sandbox for
hostile native code.

This module uses only the standard library at import time. The diarization worker
loads it by file path in an isolated interpreter, without importing ``openmed``.
"""

from __future__ import annotations

import os
import socket
from collections.abc import Callable
from typing import Any


class NetworkBlock:
    """Count the network calls refused in this process."""

    def __init__(self) -> None:
        self.attempts = 0


def block_network(error: Callable[[], Exception]) -> NetworkBlock:
    """Refuse Python socket connections and DNS lookups in this process.

    Args:
        error: Builds the exception raised for each refused call.

    Returns:
        A live counter, so a worker can also fail when a library swallowed the
        exception.
    """
    block = NetworkBlock()

    def offline(*_: Any, **__: Any) -> Any:
        block.attempts += 1
        raise error()

    socket.create_connection = offline
    socket.getaddrinfo = offline
    socket.socket.connect = offline  # type: ignore[method-assign]
    socket.socket.connect_ex = offline  # type: ignore[method-assign]
    return block


def force_offline_environment() -> None:
    """Set the Hugging Face offline flags for libraries imported later."""
    # Hub offline mode also disables its telemetry; no opt-out switch is exposed.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"


def force_hub_offline() -> None:
    """Turn on offline mode in a Hub client that may already be imported.

    Hub reads its environment flag once, at import. A spawned main module may
    have imported it before :func:`force_offline_environment` ran.
    """
    from huggingface_hub import constants as hub_constants

    hub_constants.HF_HUB_OFFLINE = True


def silence_output() -> None:
    """Send stdout and stderr to the null device, including native writes.

    A worker that replies on stdout must duplicate that descriptor first.
    """
    with open(os.devnull, "wb") as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
