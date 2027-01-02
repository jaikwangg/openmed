"""PyInstaller entry point that silences library output before OpenMed import."""

import logging
import warnings

logging.disable(logging.CRITICAL)
# Stderr carries only JSON records, and desktop users cannot change the bundled
# Python, so the Python 3.11 notice must not reach it.
warnings.filterwarnings(
    "ignore", message="OpenMed 6.0 requires", category=FutureWarning
)

from openmed.service.sidecar import main  # noqa: E402, I001


if __name__ == "__main__":
    raise SystemExit(main())
