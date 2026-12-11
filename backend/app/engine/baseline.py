from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import numpy as np

from app.config import settings


@dataclass
class BaselineFitResult:
    success: bool
    a: float = 1.0
    b: float = 0.0
    sigma: float = 0.4
    n: int = 0
    reason: Optional[str] = None
    warning: Optional[str] = None


def fit_baseline(h1_samples: list[float], h2_samples: list[float]) -> BaselineFitResult:
    n = len(h1_samples)
    if n < 60:
        return BaselineFitResult(success=False, n=n, reason=f"Insufficient samples ({n} < 60).")

    h1 = np.array(h1_samples, dtype=float)
    h2 = np.array(h2_samples, dtype=float)

    if float(np.std(h2)) < 0.2:
        a = 1.0
        b = float(np.mean(h1 - h2))
    else:
        a_fit, b_fit = np.polyfit(h2, h1, 1)
        a = float(a_fit)
        b = float(b_fit)

    if a < 0.5 or a > 1.5:
        return BaselineFitResult(
            success=False,
            n=n,
            reason=f"Fitted slope a={a:.3f} outside valid range [0.5, 1.5].",
        )

    residuals = h1 - (a * h2 + b)
    sigma_raw = float(np.std(residuals))
    if sigma_raw > 1.0:
        return BaselineFitResult(
            success=False,
            n=n,
            reason=f"Residual std={sigma_raw:.3f} cm > 1.0 cm (too noisy for baseline).",
        )

    sigma = max(sigma_raw, settings.SIGMA_MIN_CM)
    return BaselineFitResult(success=True, a=a, b=b, sigma=sigma, n=n)


@dataclass
class LearningSession:
    node_id: str
    ends_at: datetime
    h1_samples: list[float] = field(default_factory=list)
    h2_samples: list[float] = field(default_factory=list)


class BaselineManager:
    def __init__(self):
        self._sessions: dict[str, LearningSession] = {}

    def start(self, node_id: str, now: datetime, duration_s: int = 120) -> LearningSession:
        duration_s = max(60, duration_s)
        sess = LearningSession(node_id=node_id, ends_at=now + timedelta(seconds=duration_s))
        self._sessions[node_id] = sess
        return sess

    def is_learning(self, node_id: str) -> bool:
        return node_id in self._sessions

    def add_sample(
        self, node_id: str, now: datetime, h1: Optional[float], h2: Optional[float], us1: str, us2: str
    ) -> Optional[BaselineFitResult]:
        sess = self._sessions.get(node_id)
        if not sess:
            return None
        if us1 == "OK" and us2 == "OK" and h1 is not None and h2 is not None:
            sess.h1_samples.append(h1)
            sess.h2_samples.append(h2)
        if now >= sess.ends_at:
            self._sessions.pop(node_id, None)
            return fit_baseline(sess.h1_samples, sess.h2_samples)
        return None
