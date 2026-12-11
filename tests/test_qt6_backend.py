import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from qt6.backend import Backend  # noqa: E402


def test_mock_backend_has_cards_and_selection():
    _app = QGuiApplication.instance() or QGuiApplication([])
    backend = Backend(mock=True)
    assert backend.totalCount == 8
    assert len(backend.computers) == 8
    assert backend.selectedCount == 1

    backend.selectComputer("mock-2", False)
    assert backend.selectedCount == 1
    assert next(c for c in backend.computers if c["id"] == "mock-2")["selected"] is True

    backend.selectOnline()
    assert backend.selectedCount == 7

    backend.selectNone()
    assert backend.selectedCount == 0
    backend.shutdown()
