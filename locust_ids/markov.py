"""Port of com.ids.bot.util.MarkovTransitionModel + BotPersonas.

Transition probabilities are copied verbatim from BotPersonas.java — they were
hand-designed (not derived from CICIDS2017), so this file must stay in sync
with that source rather than re-deriving anything.
"""
import random

from locust_ids.bot_state import BotState as S

_EPSILON = 1e-9


class MarkovTransitionModel:
    def __init__(self, matrix: dict[S, dict[S, float]]):
        for state, row in matrix.items():
            total = sum(row.values())
            if abs(total - 1.0) > _EPSILON:
                raise ValueError(f"Markov matrix row {state} sums to {total} (expected 1.0)")
        self._matrix = matrix

    def next_state(self, current: S) -> S:
        row = self._matrix.get(current)
        if row is None:
            raise ValueError(f"No transitions defined for state: {current}")
        roll = random.random()
        cumulative = 0.0
        for state, prob in row.items():
            cumulative += prob
            if roll < cumulative:
                return state
        return next(reversed(row.keys()))


def browsing_model() -> MarkovTransitionModel:
    return MarkovTransitionModel({
        S.HOME: {S.PRODUCTS: 0.45, S.ABOUT: 0.20, S.CONTACT: 0.15, S.PRODUCT_DETAIL: 0.20},
        S.PRODUCTS: {S.PRODUCT_DETAIL: 0.55, S.HOME: 0.20, S.ABOUT: 0.10, S.CONTACT: 0.15},
        S.PRODUCT_DETAIL: {S.PRODUCTS: 0.40, S.HOME: 0.30, S.PRODUCT_DETAIL: 0.20, S.CONTACT: 0.10},
        S.ABOUT: {S.HOME: 0.50, S.PRODUCTS: 0.30, S.CONTACT: 0.20},
        S.CONTACT: {S.HOME: 0.60, S.PRODUCTS: 0.40},
    })


def searching_model() -> MarkovTransitionModel:
    return MarkovTransitionModel({
        S.HOME: {S.PRODUCTS: 0.60, S.CONTACT: 0.15, S.ABOUT: 0.10, S.PRODUCT_DETAIL: 0.15},
        S.PRODUCTS: {S.PRODUCT_DETAIL: 0.80, S.HOME: 0.10, S.CONTACT: 0.10},
        S.PRODUCT_DETAIL: {S.PRODUCTS: 0.50, S.HOME: 0.35, S.PRODUCT_DETAIL: 0.15},
        S.ABOUT: {S.PRODUCTS: 0.60, S.HOME: 0.40},
        S.CONTACT: {S.HOME: 0.70, S.PRODUCTS: 0.30},
    })


def form_filling_model() -> MarkovTransitionModel:
    """Covers only the entry-phase "brief orientation" steps; the contact
    phase itself is not a Markov chain (see FormFillingScenario.java)."""
    return MarkovTransitionModel({
        S.HOME: {S.ABOUT: 0.5, S.PRODUCTS: 0.5},
        S.ABOUT: {S.PRODUCTS: 0.5, S.HOME: 0.5},
        S.PRODUCTS: {S.ABOUT: 0.5, S.HOME: 0.5},
    })
