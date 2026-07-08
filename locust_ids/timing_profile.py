"""Port of com.ids.bot.util.TimingProfile / TimingProfiles.

WARNING (copied from the Java source): log_mean/log_std are in log1p(MICROSECONDS)
space, clamp bounds are in milliseconds. Mixing the two spaces causes a 1000x
error — this has happened before in this project.
"""
import math
import random
from dataclasses import dataclass


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


@dataclass(frozen=True)
class TimingProfile:
    active_log_mean: float
    active_log_std: float
    active_clamp_min_ms: float
    active_clamp_max_ms: float

    idle_log_mean: float
    idle_log_std: float
    idle_clamp_min_ms: float
    idle_clamp_max_ms: float

    p_active_idle_cycle: float

    fwd_near_zero_prob: float
    fwd_log_mean: float
    fwd_log_std: float

    def sample_active_duration_ms(self) -> float:
        log_val = random.gauss(self.active_log_mean, self.active_log_std)
        ms = math.expm1(log_val) / 1000.0
        return _clamp(ms, self.active_clamp_min_ms, self.active_clamp_max_ms)

    def sample_idle_duration_ms(self) -> float:
        log_val = random.gauss(self.idle_log_mean, self.idle_log_std)
        ms = math.expm1(log_val) / 1000.0
        return _clamp(ms, self.idle_clamp_min_ms, self.idle_clamp_max_ms)

    def sample_fwd_wait_ms(self) -> float:
        if random.random() < self.fwd_near_zero_prob:
            return random.uniform(1.0, 50.0)
        for _ in range(100):
            log_val = random.gauss(self.fwd_log_mean, self.fwd_log_std)
            ms = math.expm1(log_val) / 1000.0
            if 0 < ms < 120_000.0:
                return ms
        return 500.0

    def should_have_active_idle_cycle(self) -> bool:
        return random.random() < self.p_active_idle_cycle


def browsing() -> TimingProfile:
    return TimingProfile(
        active_log_mean=12.0997, active_log_std=1.3301,
        active_clamp_min_ms=10.0, active_clamp_max_ms=7010.0,
        idle_log_mean=16.4975, idle_log_std=0.7036,
        idle_clamp_min_ms=6000.0, idle_clamp_max_ms=60000.0,
        p_active_idle_cycle=0.915,
        fwd_near_zero_prob=0.001, fwd_log_mean=14.8389, fwd_log_std=1.4648,
    )


def searching() -> TimingProfile:
    return TimingProfile(
        active_log_mean=11.7473, active_log_std=2.1462,
        active_clamp_min_ms=10.0, active_clamp_max_ms=3000.0,
        idle_log_mean=15.9133, idle_log_std=0.6580,
        idle_clamp_min_ms=5000.0, idle_clamp_max_ms=65000.0,
        p_active_idle_cycle=0.164,
        fwd_near_zero_prob=0.001, fwd_log_mean=12.0586, fwd_log_std=2.3283,
    )


def form_filling() -> TimingProfile:
    """Same parameters as searching(), but a lower p_active_idle_cycle (0.05)."""
    return TimingProfile(
        active_log_mean=11.7473, active_log_std=2.1462,
        active_clamp_min_ms=10.0, active_clamp_max_ms=3000.0,
        idle_log_mean=15.9133, idle_log_std=0.6580,
        idle_clamp_min_ms=5000.0, idle_clamp_max_ms=65000.0,
        p_active_idle_cycle=0.05,
        fwd_near_zero_prob=0.001, fwd_log_mean=12.0586, fwd_log_std=2.3283,
    )
