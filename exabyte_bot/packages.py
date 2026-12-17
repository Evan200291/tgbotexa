"""Plans are DATA. Edit the constants below to change prices or durations.

`category` lets other digital products be added later without changing code paths.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---- Easy-to-edit constants -------------------------------------------------
MONTHLY_PRICE_MMK = 3_500
RESELLER_MONTHLY_PRICE_MMK = 2_300
DAYS_PER_MONTH = 30

TRIAL_QUOTA_GB = 5
TRIAL_DAYS = 7
TRIAL_COOLDOWN_DAYS = 7  # a new trial may be claimed this long after the previous claim

PAID_DEVICES = 1
REGENERATE_COOLDOWN_HOURS = 24
ORDER_EXPIRY_HOURS = 24
# -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Plan:
    id: str
    category: str
    name: str  # Burmese display name
    months: int
    days: int
    discount_mmk: int = 0
    override_price_mmk: int | None = None
    quota_gb: int | None = None  # None = unlimited
    devices: int = PAID_DEVICES
    badge: str | None = None  # strings.py key, or None
    description: str = ""
    best_value: bool = False
    multi_server: bool = False  # True = GB plan (can switch servers & shares GB across servers)

    @property
    def original_price_mmk(self) -> int:
        if self.override_price_mmk is not None:
            return self.override_price_mmk
        return self.months * MONTHLY_PRICE_MMK

    @property
    def price_mmk(self) -> int:
        if self.override_price_mmk is not None:
            return self.override_price_mmk
        return self.original_price_mmk - self.discount_mmk

    @property
    def reseller_price_mmk(self) -> int:
        return self.months * RESELLER_MONTHLY_PRICE_MMK

    def price_for(self, *, is_reseller: bool = False) -> int:
        return self.reseller_price_mmk if is_reseller else self.price_mmk

    @property
    def unlimited(self) -> bool:
        return self.quota_gb is None

    @property
    def quota_bytes(self) -> int:
        return 0 if self.quota_gb is None else self.quota_gb * 1024**3


PLANS: tuple[Plan, ...] = (
    # --- Unlimited Data Plans (1 Device limit, locked to 1 chosen Server) ---
    Plan(id="vpn_1m", category="vpn", name="1 လ (Unlimited)", months=1, days=1 * DAYS_PER_MONTH),
    Plan(
        id="vpn_3m", category="vpn", name="3 လ (Unlimited)", months=3, days=3 * DAYS_PER_MONTH,
        discount_mmk=500, badge="badge_save",
    ),
    Plan(
        id="vpn_6m", category="vpn", name="6 လ (Unlimited)", months=6, days=6 * DAYS_PER_MONTH,
        discount_mmk=1_000, badge="badge_best", best_value=True,
    ),
    # --- Shared GB Data Plans (Multi-Server switching, shared GB balance across servers) ---
    Plan(
        id="vpn_gb_1m", category="vpn_gb", name="1 လ (100 GB)", months=1,
        days=1 * DAYS_PER_MONTH, quota_gb=100, multi_server=True,
    ),
    Plan(
        id="vpn_gb_3m", category="vpn_gb", name="3 လ (300 GB)", months=3,
        days=3 * DAYS_PER_MONTH, quota_gb=300, discount_mmk=500, badge="badge_save",
        multi_server=True,
    ),
    Plan(
        id="vpn_gb_6m", category="vpn_gb", name="6 လ (600 GB)", months=6,
        days=6 * DAYS_PER_MONTH, quota_gb=600, discount_mmk=1_000, badge="badge_best",
        best_value=True, multi_server=True,
    ),
)

EXABYTE_PLANS: tuple[Plan, ...] = (
    # --- Unlimited traffic (Device 1 လုံးတည်းအတွက်သာ) ---
    Plan(
        id="vpn_1m", category="vpn", name="1 လ (Unlimited)", months=1,
        days=1 * DAYS_PER_MONTH, override_price_mmk=5_000, devices=1,
    ),
    Plan(
        id="vpn_3m", category="vpn", name="3 လ (Unlimited)", months=3,
        days=3 * DAYS_PER_MONTH, override_price_mmk=14_000, devices=1,
        badge="badge_save",
    ),
    Plan(
        id="vpn_6m", category="vpn", name="6 လ (Unlimited)", months=6,
        days=6 * DAYS_PER_MONTH, override_price_mmk=28_000, devices=1,
        badge="badge_best", best_value=True,
    ),
    # --- GB Limit Plan (Device Limit မရှိ။) ---
    Plan(
        id="vpn_gb_1m", category="vpn_gb", name="1 လ (100 GB)", months=1,
        days=1 * DAYS_PER_MONTH, override_price_mmk=5_000, quota_gb=100,
        devices=0, multi_server=True,
    ),
    Plan(
        id="vpn_gb_3m", category="vpn_gb", name="3 လ (300 GB)", months=3,
        days=3 * DAYS_PER_MONTH, override_price_mmk=14_000, quota_gb=300,
        devices=0, badge="badge_save", multi_server=True,
    ),
    Plan(
        id="vpn_gb_6m", category="vpn_gb", name="6 လ (650 GB)", months=6,
        days=6 * DAYS_PER_MONTH, override_price_mmk=28_000, quota_gb=650,
        devices=0, badge="badge_best", best_value=True, multi_server=True,
    ),
)

RESELLER_PLANS: tuple[Plan, ...] = (
    # --- Unlimited traffic (Device 1 လုံး) — 1 to 12 Months @ 2,300 ks/month ---
    Plan(
        id="vpn_1m", category="vpn", name="1 လ (Unlimited)", months=1,
        days=1 * DAYS_PER_MONTH, override_price_mmk=5_000, devices=1,
    ),
    Plan(
        id="vpn_2m", category="vpn", name="2 လ (Unlimited)", months=2,
        days=2 * DAYS_PER_MONTH, override_price_mmk=10_000, devices=1,
    ),
    Plan(
        id="vpn_3m", category="vpn", name="3 လ (Unlimited)", months=3,
        days=3 * DAYS_PER_MONTH, override_price_mmk=14_000, devices=1,
        badge="badge_save",
    ),
    Plan(
        id="vpn_6m", category="vpn", name="6 လ (Unlimited)", months=6,
        days=6 * DAYS_PER_MONTH, override_price_mmk=28_000, devices=1,
        badge="badge_best", best_value=True,
    ),
    Plan(
        id="vpn_12m", category="vpn", name="12 လ (Unlimited)", months=12,
        days=12 * DAYS_PER_MONTH, override_price_mmk=55_000, devices=1,
        badge="badge_best", best_value=True,
    ),
    # --- GB Limit Plan (Device Limit မရှိ) — 1 to 12 Months @ 2,300 ks/month ---
    Plan(
        id="vpn_gb_1m", category="vpn_gb", name="1 လ (100 GB)", months=1,
        days=1 * DAYS_PER_MONTH, override_price_mmk=5_000, quota_gb=100,
        devices=0, multi_server=False,
    ),
    Plan(
        id="vpn_gb_2m", category="vpn_gb", name="2 လ (200 GB)", months=2,
        days=2 * DAYS_PER_MONTH, override_price_mmk=10_000, quota_gb=200,
        devices=0, multi_server=False,
    ),
    Plan(
        id="vpn_gb_3m", category="vpn_gb", name="3 လ (300 GB)", months=3,
        days=3 * DAYS_PER_MONTH, override_price_mmk=14_000, quota_gb=300,
        devices=0, badge="badge_save", multi_server=False,
    ),
    Plan(
        id="vpn_gb_6m_500", category="vpn_gb", name="6 လ (500 GB)", months=6,
        days=6 * DAYS_PER_MONTH, override_price_mmk=28_000, quota_gb=500,
        devices=0, badge="badge_best", best_value=True, multi_server=False,
    ),
    Plan(
        id="vpn_gb_12m", category="vpn_gb", name="12 လ (1000 GB)", months=12,
        days=12 * DAYS_PER_MONTH, override_price_mmk=55_000, quota_gb=1000,
        devices=0, badge="badge_best", best_value=True, multi_server=False,
    ),
)

_BY_ID = {**{p.id: p for p in RESELLER_PLANS}, **{p.id: p for p in PLANS}}
_EXABYTE_BY_ID = {**{p.id: p for p in RESELLER_PLANS}, **{p.id: p for p in EXABYTE_PLANS}}
_RESELLER_BY_ID = {p.id: p for p in RESELLER_PLANS}


def get_plan(plan_id: str, *, exabyte: bool = False, reseller: bool = False) -> Plan | None:
    if reseller and plan_id in _RESELLER_BY_ID:
        return _RESELLER_BY_ID[plan_id]
    return (_EXABYTE_BY_ID if exabyte else _BY_ID).get(plan_id)


def plans_in(category: str, *, exabyte: bool = False) -> list[Plan]:
    src = EXABYTE_PLANS if exabyte else PLANS
    return [p for p in src if p.category == category]


def all_plans(*, exabyte: bool = False) -> list[Plan]:
    return list(EXABYTE_PLANS if exabyte else PLANS)


def reseller_plans_in(category: str) -> list[Plan]:
    return [p for p in RESELLER_PLANS if p.category == category]


def all_reseller_plans() -> list[Plan]:
    return list(RESELLER_PLANS)

