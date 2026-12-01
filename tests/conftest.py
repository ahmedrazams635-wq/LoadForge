from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.sample_api import SampleAPIServer


@pytest.fixture()
def api_server():
    server = SampleAPIServer(port=0).start()
    yield server
    server.stop()
