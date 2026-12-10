import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from core.config import AppConfig, ConfigManager  # noqa: E402
from core.key_manager import DEFAULT_UNIFIED_SECRET  # noqa: E402


def test_legacy_weak_key_is_replaced():
    cfg = AppConfig.from_dict({"auth_key": "veyon-classroom-2026"})
    assert cfg.auth_key == DEFAULT_UNIFIED_SECRET


def test_unlock_on_disconnect_defaults_to_true_and_can_be_disabled():
    assert AppConfig.from_dict({}).unlock_on_disconnect is True
    assert AppConfig.from_dict({"unlock_on_disconnect": False}).unlock_on_disconnect is False


def test_config_manager_roundtrip(tmp_path):
    path = tmp_path / "config_teacher.json"
    manager = ConfigManager(path=str(path), edition="teacher")
    manager.config.cursor_label = "Преподаватель"
    manager.config.unlock_on_disconnect = False
    manager.save()

    reloaded = ConfigManager(path=str(path), edition="teacher")
    assert reloaded.config.cursor_label == "Преподаватель"
    assert reloaded.config.unlock_on_disconnect is False
    assert reloaded.config.rooms
