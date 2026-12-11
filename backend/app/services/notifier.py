import time
from typing import Optional

from app.config import settings
from app.services.telegram import send_telegram_message

_last_sent_by_node: dict[str, float] = {}


def reset_cooldowns() -> None:
    _last_sent_by_node.clear()


def format_alert_message(
    node_id: str,
    node_name: str,
    lat: float,
    lng: float,
    is_simulated: bool,
    level: str,
    explanation: str,
    constriction: float,
    eta_s: Optional[float],
    event_type: str,
) -> str:
    tag = " [SIMULATED]" if is_simulated else ""
    marker = f"[{event_type.upper()}: {level.upper()}]"
    lines = [
        f"{marker} {node_name}{tag}",
        explanation,
        f"Constriction: {round(constriction)}%",
    ]
    if eta_s is not None:
        lines.append(f"ETA to overflow: {max(1, round(eta_s / 60))} min")
    lines.append(f"Map: https://www.google.com/maps?q={lat},{lng}")
    lines.append(f"Dashboard: {settings.DASHBOARD_BASE_URL.rstrip('/')}/node/{node_id}")
    return "\n".join(lines)


def notify_alert(
    node_id: str,
    node_name: str,
    lat: float,
    lng: float,
    is_simulated: bool,
    level: str,
    explanation: str,
    constriction: float = 0.0,
    eta_s: Optional[float] = None,
    event_type: str = "alert",
    is_escalation: bool = False,
) -> bool:
    if is_simulated and not settings.TELEGRAM_SIM_ALERTS:
        return False

    now = time.monotonic()
    last = _last_sent_by_node.get(node_id, 0.0)
    if not is_escalation and (now - last) < 60.0:
        return False

    msg = format_alert_message(
        node_id=node_id,
        node_name=node_name,
        lat=lat,
        lng=lng,
        is_simulated=is_simulated,
        level=level,
        explanation=explanation,
        constriction=constriction,
        eta_s=eta_s,
        event_type=event_type,
    )
    sent = send_telegram_message(msg)
    if sent:
        _last_sent_by_node[node_id] = now
    return sent
