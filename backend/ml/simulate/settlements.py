"""Deterministic synthetic merchant and daily UPI settlement generator.

Generates realistic daily settlement series in integer paise across three
merchant archetypes (kirana, pharmacy, small_wholesale) with weekday patterns,
monthly payday cycles, festival surges, and slow-week shocks.
All outputs are explicitly labelled synthetic.
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from app.core.money import Paise, to_paise


class MerchantArchetype(StrEnum):
    """Supported synthetic merchant archetypes."""

    KIRANA = "kirana"
    PHARMACY = "pharmacy"
    SMALL_WHOLESALE = "small_wholesale"


@dataclass(frozen=True, slots=True)
class ArchetypeProfile:
    """Parameters governing daily settlement generation for an archetype."""

    base_daily_paise: int
    weekday_multipliers: tuple[float, float, float, float, float, float, float]
    noise_sigma: float
    shock_prob: float
    shock_drop_min: float
    shock_drop_max: float
    supplier_cycle_days: int
    supplier_obligation_paise: int


ARCHETYPE_PROFILES: dict[MerchantArchetype, ArchetypeProfile] = {
    MerchantArchetype.KIRANA: ArchetypeProfile(
        base_daily_paise=420_000,  # ₹4,200/day
        weekday_multipliers=(0.90, 0.92, 0.95, 0.98, 1.05, 1.22, 1.18),
        noise_sigma=0.14,
        shock_prob=0.04,
        shock_drop_min=0.35,
        shock_drop_max=0.65,
        supplier_cycle_days=7,
        supplier_obligation_paise=1_800_000,  # ₹18,000 weekly distributor payment
    ),
    MerchantArchetype.PHARMACY: ArchetypeProfile(
        base_daily_paise=580_000,  # ₹5,800/day
        weekday_multipliers=(1.04, 1.02, 1.00, 1.00, 1.03, 1.08, 0.88),
        noise_sigma=0.10,
        shock_prob=0.025,
        shock_drop_min=0.30,
        shock_drop_max=0.55,
        supplier_cycle_days=14,
        supplier_obligation_paise=4_200_000,  # ₹42,000 biweekly stockist invoice
    ),
    MerchantArchetype.SMALL_WHOLESALE: ArchetypeProfile(
        base_daily_paise=1_150_000,  # ₹11,500/day
        weekday_multipliers=(1.12, 1.10, 1.08, 1.05, 1.15, 0.95, 0.55),
        noise_sigma=0.18,
        shock_prob=0.05,
        shock_drop_min=0.40,
        shock_drop_max=0.70,
        supplier_cycle_days=10,
        supplier_obligation_paise=6_500_000,  # ₹65,000 10-day lot payment
    ),
}


@dataclass(frozen=True, slots=True)
class SyntheticMerchant:
    """Synthetic merchant metadata (never real PII)."""

    merchant_id: str
    display_name: str
    archetype: MerchantArchetype
    language: str
    is_synthetic: bool = True


@dataclass(frozen=True, slots=True)
class SyntheticSettlement:
    """Single day's synthetic UPI settlement."""

    merchant_id: str
    settlement_date: date
    amount_paise: Paise
    source: str = "synthetic_paytm_mock"
    is_synthetic: bool = True
    is_shock_day: bool = False


def _festival_multiplier(d: date) -> float:
    """Apply seasonal/festival uplift (e.g. Oct-Nov Diwali window, Apr Ugadi/Vishu)."""
    if (d.month == 10 and d.day >= 20) or (d.month == 11 and d.day <= 10):
        return 1.38
    if d.month == 4 and 10 <= d.day <= 18:
        return 1.18
    if d.day <= 5:
        # Early-month salary week bump
        return 1.12
    return 1.0


def generate_synthetic_merchants(
    count: int,
    *,
    seed: int = 42,
) -> list[SyntheticMerchant]:
    """Generate `count` labelled synthetic merchants across all archetypes."""
    rng = random.Random(seed)  # noqa: S311
    archetypes: tuple[MerchantArchetype, ...] = tuple(MerchantArchetype)
    languages = ("en", "hi", "kn")
    merchants: list[SyntheticMerchant] = []
    for idx in range(count):
        arch = archetypes[idx % len(archetypes)]
        lang = languages[idx % len(languages)]
        merchants.append(
            SyntheticMerchant(
                merchant_id=f"syn-m-{idx + 1:05d}",
                display_name=f"Synthetic {arch.value.title()} #{idx + 1}",
                archetype=arch,
                language=lang if rng.random() > 0.1 else "en",
                is_synthetic=True,
            )
        )
    return merchants


def generate_settlement_series(
    *,
    merchant_id: str,
    archetype: MerchantArchetype,
    start_date: date,
    days: int = 365,
    seed: int = 42,
    inject_slow_week_at_day: int | None = None,
) -> list[SyntheticSettlement]:
    """Generate `days` of daily synthetic settlements in integer paise."""
    rng = random.Random(seed)  # noqa: S311
    profile = ARCHETYPE_PROFILES[archetype]
    scale = rng.uniform(0.75, 1.35)
    series: list[SyntheticSettlement] = []

    shock_remaining = 0
    shock_factor = 1.0

    for offset in range(days):
        current = start_date + timedelta(days=offset)
        weekday_mult = profile.weekday_multipliers[current.weekday()]
        fest_mult = _festival_multiplier(current)
        noise = max(0.45, rng.gauss(1.0, profile.noise_sigma))

        is_shock = False
        if (
            inject_slow_week_at_day is not None
            and inject_slow_week_at_day <= offset < inject_slow_week_at_day + 5
        ):
            is_shock = True
            active_shock = 0.30
        elif shock_remaining > 0:
            is_shock = True
            active_shock = shock_factor
            shock_remaining -= 1
        elif rng.random() < profile.shock_prob:
            is_shock = True
            shock_remaining = rng.randint(2, 4)
            shock_factor = 1.0 - rng.uniform(profile.shock_drop_min, profile.shock_drop_max)
            active_shock = shock_factor
        else:
            active_shock = 1.0

        raw_paise = int(
            profile.base_daily_paise * scale * weekday_mult * fest_mult * noise * active_shock
        )
        # Floor at ₹200/day (20,000 paise) so synthetic series stays positive
        clamped = to_paise(max(20_000, raw_paise))
        series.append(
            SyntheticSettlement(
                merchant_id=merchant_id,
                settlement_date=current,
                amount_paise=clamped,
                source="synthetic_paytm_mock",
                is_synthetic=True,
                is_shock_day=is_shock,
            )
        )
    return series
