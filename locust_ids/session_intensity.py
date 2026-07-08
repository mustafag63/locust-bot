"""Port of com.ids.bot.util.SessionIntensity."""
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class SessionIntensity:
    mean_steps: float
    std_dev: float
    min_steps: int
    max_steps: int

    def sample(self) -> int:
        raw = random.gauss(self.mean_steps, self.std_dev)
        count = round(raw)
        return max(self.min_steps, min(self.max_steps, count))


BROWSING = SessionIntensity(8.0, 2.5, 3, 15)
SEARCHING = SessionIntensity(5.0, 1.8, 2, 10)
FORM_FILLING = SessionIntensity(3.0, 1.2, 1, 6)
