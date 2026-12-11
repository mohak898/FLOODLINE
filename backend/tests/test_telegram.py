from unittest.mock import patch

from app.config import settings
from app.services.notifier import notify_alert, reset_cooldowns


def test_telegram_blank_skips(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setattr(settings, "TELEGRAM_CHAT_ID", "")
    reset_cooldowns()
    assert notify_alert("FLOODLINE-001", "Demo Node 1", 12.97, 77.59, False, "warning", "Test") is False


def test_telegram_send_and_cooldown(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "fake-token")
    monkeypatch.setattr(settings, "TELEGRAM_CHAT_ID", "12345")
    reset_cooldowns()

    with patch("app.services.telegram.httpx.post") as mock_post:
        mock_post.return_value.raise_for_status = lambda: None
        ok1 = notify_alert(
            "FLOODLINE-001", "Demo Node 1", 12.9716, 77.5946, False, "warning", "Blockage detected", 55.0, 600.0
        )
        assert ok1 is True
        text = mock_post.call_args.kwargs["json"]["text"]
        assert "https://www.google.com/maps?q=12.9716,77.5946" in text
        assert "/node/FLOODLINE-001" in text

        # Non-escalation within 60s should be blocked by cooldown
        ok2 = notify_alert(
            "FLOODLINE-001", "Demo Node 1", 12.9716, 77.5946, False, "warning", "Still blocked", 55.0, None, is_escalation=False
        )
        assert ok2 is False
        assert mock_post.call_count == 1
