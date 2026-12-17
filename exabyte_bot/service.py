"""Business rules: trials, orders/payments, renewals, key regeneration, status, usage sync.

Rules of thumb used throughout:
* One key (subscription row) per user. Renewals/upgrades update it, never add a second.
* Per-user asyncio locks serialise actions of one user, so double taps cannot race.
* The panel is called BEFORE the DB is changed where possible; if the panel is down
  we raise PanelUnavailable and nothing has changed, so the action can simply be retried.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import csv
import io
import json
import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import aiosqlite

from . import packages as P
from .db import Database
from .packages import Plan, get_plan
from .strings import t
from .util import (
    GB,
    MS_PER_DAY,
    Clock,
    days_left,
    fmt_date,
    fmt_duration_my,
    fmt_mmk,
    from_ms,
    iso,
    local_day_start_ms,
    local_month_start_ms,
    new_client_email,
    new_order_code,
    new_sub_id,
    to_ms,
    utcnow,
)
from .xui import (
    ClientSpec,
    Inbound,
    PanelAPIError,
    PanelAuthError,
    PanelUnavailable,
    XUIClient,
    XUIError,
    build_ss_link,
    client_method_for,
    generate_password,
    traffic_from_stats,
)

log = logging.getLogger(__name__)

OPEN_STATES = ("pending_payment", "awaiting_review")


# ---------------------------------------------------------------- errors
class ServiceError(Exception):
    """Business-rule refusal. `key`/`params` map to a Burmese message in strings.py."""

    key = "generic_error"

    def __init__(self, **params: Any):
        self.params = params
        super().__init__(self.key)

    def message(self) -> str:
        return t(self.key, **self.params)


class TrialTooEarly(ServiceError):
    key = "trial_too_early"

    def __init__(self, next_at: datetime, now: datetime):
        self.next_at = next_at
        self.seconds_left = max(int((next_at - now).total_seconds()), 0)
        super().__init__(remaining=fmt_duration_my(next_at - now))


class TrialPaidActive(ServiceError):
    key = "trial_paid_active"


class OpenOrderExists(ServiceError):
    key = "order_open_exists"


class OrderNotFound(ServiceError):
    key = "order_not_found"


class OrderBadState(ServiceError):
    key = "order_bad_state"


class DuplicateScreenshot(ServiceError):
    key = "order_duplicate_screenshot"


class RegenNotAllowed(ServiceError):
    key = "regen_not_allowed"


class RegenTooEarly(ServiceError):
    key = "regen_too_early"


class NoKey(ServiceError):
    key = "no_key"


class UnknownPlan(ServiceError):
    key = "generic_error"


class ServerSwitchNotAllowed(ServiceError):
    key = "server_switch_not_allowed"


class InsufficientBalance(ServiceError):
    key = "insufficient_balance"

    def __init__(self, required: int, balance: int):
        self.required = required
        self.balance = balance
        super().__init__(required=fmt_mmk(required), balance=fmt_mmk(balance))


# ---------------------------------------------------------------- views
@dataclass
class KeyView:
    user_id: int
    kind: str
    email: str
    password: str
    link: str
    plan_id: str | None
    quota_bytes: int
    used_bytes: int
    expiry_ms: int
    enabled: bool
    status: str  # active | expired | disabled
    sub_id: str = ""
    id: int = 0
    panel_id: int = 0
    multi_server: bool = False

    @property
    def unlimited(self) -> bool:
        return self.quota_bytes == 0

    @property
    def remaining_bytes(self) -> int:
        return max(self.quota_bytes - self.used_bytes, 0) if self.quota_bytes > 0 else 0

    @property
    def quota_exhausted(self) -> bool:
        return not self.unlimited and self.used_bytes >= self.quota_bytes


@dataclass
class Order:
    code: str
    user_id: int
    plan_id: str
    amount: int
    state: str
    screenshot_file_id: str | None
    screenshot_unique_id: str | None
    reviewed_by: int | None
    reason: str | None
    created_at: int
    target_sub_id: int | None = None
    panel_id: int = 0
    _exabyte: bool = False

    @property
    def plan(self) -> Plan:
        plan = get_plan(self.plan_id, exabyte=self._exabyte)
        assert plan is not None
        return plan

    @property
    def amount_text(self) -> str:
        return fmt_mmk(self.amount)

    @classmethod
    def from_row(cls, r: aiosqlite.Row, *, exabyte: bool = False) -> Order:
        keys = set(r.keys())
        return cls(
            **{
                k: r[k]
                for k in cls.__dataclass_fields__
                if k in keys
            },
            _exabyte=exabyte,
        )


@dataclass
class ReviewResult:
    order: Order
    key: KeyView | None
    already: bool  # True when this call was a duplicate (double tap) and changed nothing


# ---------------------------------------------------------------- service
class Service:
    def __init__(self, db: Database, xui: XUIClient, *, inbound_remark: str, server_host: str,
                 clock: Clock = utcnow, exabyte_plans: bool = False, trial_host: str | None = None):
        self.db = db
        self.xui = xui
        self.inbound_remark = inbound_remark
        self.server_host = server_host
        self.now = clock
        self.exabyte_plans = exabyte_plans
        self.trial_host = trial_host
        self._inbound: Inbound | None = None
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        # Extra 3X-UI panels keyed by panels.id -> XUIClient (allows test transport injection)
        self._extra_xui: dict[int, XUIClient] = {}
        self._panels_cache: dict[int, dict[str, Any]] = {}

    # ----- startup / inbound
    async def _ensure_inbound(self) -> Inbound:
        if self._inbound is None:
            ib = await self.xui.find_inbound(self.inbound_remark)
            ib.validate()
            self._inbound = ib
            log.info("using inbound id=%s port=%s method=%s", ib.id, ib.port, ib.method)
        return self._inbound

    async def startup(self) -> Inbound | None:
        # Single-server sgsep mode: if sgsep is the primary server, disable any
        # legacy secondary panel rows so users never receive duplicate keys.
        if self.server_host == "sgsep.lhpvpn.online":
            await self.db.execute(
                "UPDATE panels SET enabled=0 WHERE server_host=?",
                ("sgsep.lhpvpn.online",),
            )
        await self._refresh_panels_cache()
        try:
            return await self._ensure_inbound()
        except (PanelUnavailable, PanelAuthError) as exc:
            log.warning("Primary 3X-UI panel not reachable at startup (%s). Will retry dynamically.", exc)
            return None

    async def _get_extra_client(self, row: aiosqlite.Row) -> tuple[XUIClient, Inbound]:
        pid = int(row["id"])
        client = self._extra_xui.get(pid)
        if client is None:
            client = XUIClient(
                row["base_url"],
                row["username"],
                row["password"],
                verify_tls=bool(row["verify_tls"]),
            )
            self._extra_xui[pid] = client
        ib = Inbound(
            id=int(row["inbound_id"]),
            remark=row["inbound_remark"],
            port=int(row["port"]),
            method=row["method"],
            server_key=row["server_key"],
        )
        return client, ib

    async def _replicate_extra_panels(
        self,
        op: str,
        *,
        required_panel_ids: set[int] | None = None,
        tg_id: int = 0,
        email: str = "",
        password: str = "",
        sub_id: str = "",
        quota: int = 0,
        expiry_ms: int = 0,
        limit_ip: int = 1,
        enable: bool = True,
        comment: str = "",
    ) -> None:
        rows = await self.db.fetchall("SELECT * FROM panels WHERE enabled=1 ORDER BY id")
        required = required_panel_ids or set()
        if required - {int(r["id"]) for r in rows}:
            raise PanelUnavailable("Required 3X-UI panel is not enabled")
        for r in rows:
            try:
                client, ib = await self._get_extra_client(r)
                spec = ClientSpec(
                    email=email,
                    password=password,
                    method=client_method_for(ib.method),
                    total_bytes=quota,
                    expiry_ms=expiry_ms,
                    limit_ip=limit_ip,
                    enable=(
                        enable
                        and (
                            comment != "trial"
                            or not self.trial_host
                            or r["server_host"] == self.trial_host
                        )
                    ),
                    tg_id=tg_id,
                    sub_id=sub_id,
                    comment=comment,
                )
                if op == "add":
                    await client.add_client(ib.id, spec)
                    if int(r["id"]) in required:
                        saved = await client.get_inbound(ib.id)
                        if not any(existing.get("email") == email for existing in saved.clients):
                            raise PanelUnavailable("Required 3X-UI panel did not retain the key")
                elif op == "update":
                    # An earlier best-effort replication may have left this
                    # panel without the key. Recreate it during the next edit.
                    inbound = await client.get_inbound(ib.id)
                    if not any(existing.get("email") == email for existing in inbound.clients):
                        await client.add_client(ib.id, spec)
                    else:
                        await client.update_client(ib.id, spec)
                elif op == "delete":
                    await client.delete_client(ib.id, email)
                elif op == "reset":
                    await client.reset_traffic(ib.id, email)
            except Exception as exc:
                log.warning("extra panel id=%s failed op=%s (%s)",
                            r["id"], op, type(exc).__name__)
                if int(r["id"]) in required:
                    raise PanelUnavailable("Required 3X-UI panel could not save the key") from None

    @property
    def inbound(self) -> Inbound:
        if self._inbound is None:
            raise RuntimeError("Service.startup() not called")
        return self._inbound

    def _lock(self, user_id: int) -> asyncio.Lock:
        return self._locks[user_id]

    def _now_ms(self) -> int:
        return to_ms(self.now())

    # ----- users
    async def ensure_user(self, tg_id: int, username: str | None = None,
                          first_name: str | None = None) -> bool:
        now = self._now_ms()
        row = await self.db.fetchone("SELECT 1 FROM users WHERE telegram_id=?", (tg_id,))
        is_new = row is None
        clean_uname = username.lstrip("@") if username else None
        await self.db.execute(
            "INSERT INTO users(telegram_id, username, first_name, created_at, last_seen_at) "
            "VALUES (?,?,?,?,?) ON CONFLICT(telegram_id) DO UPDATE SET "
            "username=COALESCE(excluded.username, users.username), "
            "first_name=COALESCE(excluded.first_name, users.first_name), "
            "last_seen_at=excluded.last_seen_at, blocked_bot=0",
            (tg_id, clean_uname, first_name, now, now),
        )
        return is_new

    async def is_reseller(self, tg_id: int) -> bool:
        row = await self.db.fetchone("SELECT is_reseller FROM users WHERE telegram_id=?", (tg_id,))
        return bool(row and row["is_reseller"])

    async def get_balance(self, tg_id: int) -> int:
        row = await self.db.fetchone("SELECT balance_mmk FROM users WHERE telegram_id=?", (tg_id,))
        return int(row["balance_mmk"]) if row and row["balance_mmk"] is not None else 0

    async def get_reseller_info(self, tg_id: int) -> dict[str, Any]:
        row = await self.db.fetchone(
            "SELECT is_reseller, balance_mmk FROM users WHERE telegram_id=?", (tg_id,)
        )
        is_res = bool(row and row["is_reseller"])
        bal = int(row["balance_mmk"]) if row and row["balance_mmk"] is not None else 0
        return {
            "is_reseller": is_res,
            "balance_mmk": bal,
            "balance_text": fmt_mmk(bal),
        }

    async def list_resellers(self) -> list[dict[str, Any]]:
        rows = await self.db.fetchall(
            "SELECT u.*, (SELECT COUNT(*) FROM subscriptions s WHERE s.user_id = u.telegram_id) AS key_count "
            "FROM users u WHERE u.is_reseller = 1 ORDER BY u.balance_mmk DESC, u.telegram_id ASC"
        )
        out: list[dict[str, Any]] = []
        for r in rows:
            bal = int(r["balance_mmk"] or 0)
            out.append({
                "telegram_id": int(r["telegram_id"]),
                "username": r["username"] or "-",
                "first_name": r["first_name"] or "-",
                "is_reseller": bool(r["is_reseller"]),
                "balance_mmk": bal,
                "balance_text": fmt_mmk(bal),
                "key_count": int(r["key_count"] or 0),
            })
        return out

    async def admin_upsert_reseller(
        self,
        admin_id: int,
        tg_id: int,
        *,
        username: str | None = None,
        add_balance_mmk: int = 0,
        set_balance_mmk: int | None = None,
        is_reseller: bool = True,
    ) -> dict[str, Any]:
        now = self._now_ms()
        clean_uname = username.strip().lstrip("@") if username and username.strip() else None
        async with self._lock(tg_id):
            row = await self.db.fetchone("SELECT * FROM users WHERE telegram_id=?", (tg_id,))
            cur_bal = int(row["balance_mmk"] or 0) if row else 0
            if set_balance_mmk is not None:
                new_bal = int(set_balance_mmk)
            else:
                new_bal = cur_bal + int(add_balance_mmk)
            if row is None:
                await self.db.execute(
                    "INSERT INTO users(telegram_id, username, first_name, is_reseller, "
                    "balance_mmk, created_at, last_seen_at) VALUES (?,?,?,?,?,?,?)",
                    (tg_id, clean_uname, clean_uname or "Reseller", int(is_reseller), new_bal, now, now),
                )
            else:
                await self.db.execute(
                    "UPDATE users SET is_reseller=?, balance_mmk=?, "
                    "username=COALESCE(?, username) WHERE telegram_id=?",
                    (int(is_reseller), new_bal, clean_uname, tg_id),
                )
        await self.db.audit(
            admin_id,
            "upsert_reseller",
            str(tg_id),
            {
                "username": clean_uname,
                "is_reseller": is_reseller,
                "add_balance_mmk": add_balance_mmk,
                "set_balance_mmk": set_balance_mmk,
                "new_balance_mmk": new_bal,
            },
            now,
        )
        updated = await self.db.fetchone("SELECT * FROM users WHERE telegram_id=?", (tg_id,))
        assert updated is not None
        return {
            "telegram_id": tg_id,
            "username": updated["username"] or "-",
            "first_name": updated["first_name"] or "-",
            "is_reseller": bool(updated["is_reseller"]),
            "balance_mmk": int(updated["balance_mmk"] or 0),
            "balance_text": fmt_mmk(int(updated["balance_mmk"] or 0)),
        }

    async def is_banned(self, tg_id: int) -> bool:
        row = await self.db.fetchone("SELECT banned FROM users WHERE telegram_id=?", (tg_id,))
        return bool(row and row["banned"])

    # ----- key helpers
    def link_for(self, password: str, email: str, panel_id: int = 0) -> str:
        if panel_id > 0 and panel_id in self._panels_cache:
            p = self._panels_cache[panel_id]
            ib = Inbound(
                id=int(p["inbound_id"]),
                remark=p["inbound_remark"],
                port=int(p["port"]),
                method=p["method"],
                server_key=p["server_key"],
            )
            return build_ss_link(ib, password, p["server_host"], f"Exabyte-{p['name']}-{email}")
        return build_ss_link(self.inbound, password, self.server_host, f"Exabyte-{email}")

    async def _refresh_panels_cache(self) -> None:
        rows = await self.db.fetchall("SELECT * FROM panels ORDER BY id")
        self._panels_cache = {int(r["id"]): dict(r) for r in rows}

    def _status(self, row: aiosqlite.Row) -> str:
        if not row["enabled"]:
            return "disabled"
        if 0 < row["expiry_ms"] <= self._now_ms():
            return "expired"
        if row["quota_bytes"] and row["used_bytes"] >= row["quota_bytes"]:
            return "expired"
        return "active"

    def _view(self, row: aiosqlite.Row) -> KeyView:
        keys = set(row.keys())
        pid = int(row["panel_id"]) if "panel_id" in keys and row["panel_id"] is not None else 0
        ms = bool(row["multi_server"]) if "multi_server" in keys else (
            row["kind"] == "paid" and int(row["quota_bytes"]) > 0
        )
        return KeyView(
            id=int(row["id"]),
            user_id=row["user_id"], kind=row["kind"], email=row["xui_email"],
            password=row["password"], link=self.link_for(row["password"], row["xui_email"], pid),
            plan_id=row["plan_id"], quota_bytes=row["quota_bytes"], used_bytes=row["used_bytes"],
            expiry_ms=row["expiry_ms"], enabled=bool(row["enabled"]), status=self._status(row),
            sub_id=row["sub_id"], panel_id=pid, multi_server=ms,
        )

    async def _sub_rows(self, tg_id: int) -> list[aiosqlite.Row]:
        await self._refresh_panels_cache()
        return await self.db.fetchall(
            "SELECT * FROM subscriptions WHERE user_id=? ORDER BY id ASC", (tg_id,)
        )

    async def _sub_row(self, tg_id: int, sub_id: int | None = None) -> aiosqlite.Row | None:
        await self._refresh_panels_cache()
        if sub_id is not None and sub_id > 0:
            return await self.db.fetchone(
                "SELECT * FROM subscriptions WHERE id=? AND user_id=?", (sub_id, tg_id)
            )
        return await self.db.fetchone(
            "SELECT * FROM subscriptions WHERE user_id=? ORDER BY id DESC LIMIT 1", (tg_id,)
        )

    async def list_keys(self, tg_id: int) -> list[KeyView]:
        rows = await self._sub_rows(tg_id)
        return [self._view(r) for r in rows]

    async def _refresh_pending_expiry(self, sub: aiosqlite.Row) -> aiosqlite.Row:
        """Read first-use deadlines before a mutation can overwrite a panel's activation.

        Call under the user's lock. Only panels on which this key can be used
        determine its first-use deadline. Other configured panels may be offline.
        """
        if sub["expiry_ms"] >= 0:
            return sub
        multi_server = bool(sub["multi_server"])
        assigned_panel = int(sub["panel_id"] or 0)
        clients = [self.xui] if multi_server or assigned_panel == 0 else []
        if multi_server or assigned_panel > 0:
            for panel in await self.db.fetchall("SELECT * FROM panels WHERE enabled=1"):
                if multi_server or int(panel["id"]) == assigned_panel:
                    client, _ = await self._get_extra_client(panel)
                    clients.append(client)
        if not clients:
            clients = [self.xui]
        deadlines = []
        for client in clients:
            traffic = await client.get_traffic(sub["xui_email"])
            if traffic and traffic.expiry_ms > 0:
                deadlines.append(traffic.expiry_ms)
        if deadlines:
            await self.db.execute("UPDATE subscriptions SET expiry_ms=? WHERE id=? AND expiry_ms<0",
                                  (min(deadlines), sub["id"]))
            row = await self._sub_row(sub["user_id"], sub["id"])
            assert row is not None
            return row
        return sub

    async def get_key(self, tg_id: int, key_id: int | None = None) -> KeyView | None:
        row = await self._sub_row(tg_id, key_id)
        return self._view(row) if row else None

    async def get_key_links(self, tg_id: int, key_id: int | None = None) -> list[dict[str, Any]]:
        """Return ss:// links for a key (all enabled servers if multi_server, else pinned server)."""
        row = await self._sub_row(tg_id, key_id)
        if not row:
            return []
        email, pw = row["xui_email"], row["password"]
        keys = set(row.keys())
        pid = int(row["panel_id"]) if "panel_id" in keys and row["panel_id"] is not None else 0
        ms = bool(row["multi_server"]) if "multi_server" in keys else True
        links: list[dict[str, Any]] = []
        seen_hosts: set[str] = set()
        if self._inbound is not None:
            links.append({
                "panel_id": 0,
                "name": "Singapore (SG)" if self.server_host == "sgsep.lhpvpn.online" else "Server 1 (Primary)",
                "host": self.server_host,
                "link": self.link_for(pw, email, 0),
            })
            seen_hosts.add(self.server_host.lower())
        extra = await self.db.fetchall("SELECT * FROM panels WHERE enabled=1 ORDER BY id")
        for idx, p in enumerate(extra, start=2):
            phost = str(p["server_host"] or "")
            if phost.lower() in seen_hosts:
                continue
            ib = Inbound(
                id=int(p["inbound_id"]),
                remark=p["inbound_remark"],
                port=int(p["port"]),
                method=p["method"],
                server_key=p["server_key"],
            )
            links.append({
                "panel_id": int(p["id"]),
                "name": p["name"] or f"Server {idx}",
                "host": phost,
                "link": build_ss_link(ib, pw, phost, f"Exabyte-{p['name']}-{email}"),
            })
            seen_hosts.add(phost.lower())
        if not ms:
            filtered = [item for item in links if item["panel_id"] == pid]
            return filtered if filtered else [links[0]]
        return links

    async def switch_key_server(self, tg_id: int, key_id: int, panel_id: int) -> KeyView:
        """Switch the active server of a multi-server (GB Data) key while sharing remaining GB."""
        await self._ensure_inbound()
        async with self._lock(tg_id):
            row = await self._sub_row(tg_id, key_id)
            if row is None:
                raise NoKey()
            keys = set(row.keys())
            ms = bool(row["multi_server"]) if "multi_server" in keys else (
                row["kind"] == "paid" and int(row["quota_bytes"]) > 0
            )
            if not ms:
                raise ServerSwitchNotAllowed()
            if panel_id > 0:
                p_row = await self.db.fetchone(
                    "SELECT * FROM panels WHERE id=? AND enabled=1", (panel_id,)
                )
                if p_row is None:
                    raise UnknownPlan()
            await self.db.execute(
                "UPDATE subscriptions SET panel_id=? WHERE id=? AND user_id=?",
                (panel_id, int(row["id"]), tg_id),
            )
        # Refresh shared usage across all servers so remaining GB is synced
        with contextlib.suppress(Exception):
            await self.sync_usage()
        updated = await self.get_key(tg_id, int(row["id"]))
        assert updated is not None
        return updated

    async def subscription_payload_by_sub_id(self, sub_id: str) -> str | None:
        """Return base64-encoded newline-separated ss:// links for all active panels."""
        row = await self.db.fetchone("SELECT * FROM subscriptions WHERE sub_id=?", (sub_id,))
        if not row:
            return None
        links = await self.get_key_links(int(row["user_id"]), int(row["id"]))
        raw = "\n".join(item["link"] for item in links)
        return base64.b64encode(raw.encode("utf-8")).decode("ascii")

    def _spec(self, tg_id: int, email: str, password: str, sub_id: str, quota: int,
              expiry_ms: int, limit_ip: int, enable: bool = True, comment: str = "") -> ClientSpec:
        return ClientSpec(
            email=email, password=password, method=client_method_for(self.inbound.method),
            total_bytes=quota, expiry_ms=expiry_ms, limit_ip=limit_ip,
            enable=(
                enable
                and not (comment == "trial" and self.trial_host and self.server_host != self.trial_host)
            ),
            tg_id=tg_id, sub_id=sub_id, comment=comment,
        )

    # ----- status (bot + Mini App)
    async def trial_info(self, tg_id: int) -> dict[str, Any]:
        now = self.now()
        last = await self.db.fetchone(
            "SELECT MAX(claimed_at) AS c FROM trial_claims WHERE user_id=?", (tg_id,))
        rows = await self._sub_rows(tg_id)
        paid_active = any(r["kind"] == "paid" and self._status(r) == "active" for r in rows)
        info: dict[str, Any] = {"available": True, "reason": None,
                                "next_trial_at": None, "seconds_until_next_trial": 0}
        if last and last["c"]:
            next_at = from_ms(last["c"]) + timedelta(days=P.TRIAL_COOLDOWN_DAYS)
            if now < next_at:
                info.update(available=False, reason="cooldown", next_trial_at=iso(next_at),
                            seconds_until_next_trial=int((next_at - now).total_seconds()))
        if paid_active:
            info.update(available=False, reason="paid_active")
        return info

    async def get_status(self, tg_id: int) -> dict[str, Any]:
        all_keys = await self.list_keys(tg_id)
        key = all_keys[-1] if all_keys else None
        now = self.now()
        keys_payload: list[dict[str, Any]] = []
        for k in all_keys:
            keys_payload.append({
                "id": k.id,
                "email": k.email,
                "kind": k.kind,
                "status": k.status,
                "plan_id": k.plan_id,
                "link": k.link,
                "sub_id": k.sub_id,
                "panel_id": k.panel_id,
                "multi_server": k.multi_server,
                "unlimited": k.unlimited,
                "quota_bytes": k.quota_bytes,
                "used_bytes": k.used_bytes,
                "remaining_bytes": k.remaining_bytes,
                "expiry_at": iso(from_ms(k.expiry_ms)) if k.expiry_ms > 0 else None,
                "pending_activation": k.expiry_ms < 0,
                "days_left": days_left(k.expiry_ms, now),
                "quota_exhausted": k.quota_exhausted,
                "enabled": k.enabled,
                "servers": await self.get_key_links(tg_id, k.id),
            })
        res_info = await self.get_reseller_info(tg_id)
        data: dict[str, Any] = {
            "has_key": key is not None,
            "keys": keys_payload,
            "trial": await self.trial_info(tg_id),
            "is_reseller": res_info["is_reseller"],
            "balance_mmk": res_info["balance_mmk"],
            "balance_text": res_info["balance_text"],
        }
        if key:
            data.update(
                id=key.id, kind=key.kind, status=key.status, plan_id=key.plan_id, link=key.link,
                sub_id=key.sub_id, panel_id=key.panel_id, multi_server=key.multi_server,
                servers=await self.get_key_links(tg_id, key.id),
                unlimited=key.unlimited, quota_bytes=key.quota_bytes, used_bytes=key.used_bytes,
                remaining_bytes=key.remaining_bytes,
                expiry_at=iso(from_ms(key.expiry_ms)) if key.expiry_ms > 0 else None,
                pending_activation=key.expiry_ms < 0, days_left=days_left(key.expiry_ms, now),
                quota_exhausted=key.quota_exhausted, enabled=key.enabled,
            )
        else:
            data.update(status="none", servers=[])
        return data

    # ----- trial
    async def claim_trial(self, tg_id: int, *, is_admin: bool = False) -> KeyView:
        await self._refresh_panels_cache()
        enabled_panels = [
            pid for pid, panel in self._panels_cache.items()
            if panel["enabled"] and (not self.trial_host or panel["server_host"] == self.trial_host)
        ]
        if not enabled_panels and self.trial_host and self.server_host != self.trial_host:
            raise PanelUnavailable("Singapore trial panel is unavailable")
        sg_pid = min(enabled_panels) if enabled_panels else 0
        if sg_pid == 0:
            await self._ensure_inbound()
        elif self._inbound is None:
            with contextlib.suppress(PanelUnavailable, PanelAuthError):
                await self._ensure_inbound()
        async with self._lock(tg_id):
            now = self.now()
            if not is_admin:
                info = await self.trial_info(tg_id)
                if info["reason"] == "paid_active":
                    raise TrialPaidActive()
                if info["reason"] == "cooldown":
                    next_at = str(info["next_trial_at"]).replace("Z", "+00:00")
                    raise TrialTooEarly(datetime.fromisoformat(next_at), now)

                old_trials = await self.db.fetchall(
                    "SELECT * FROM subscriptions WHERE user_id=?", (tg_id,)
                )
                for old in old_trials:
                    if self._inbound is not None:
                        with contextlib.suppress(Exception):
                            await self.xui.delete_client(self.inbound.id, old["xui_email"])
                    await self._replicate_extra_panels("delete", email=old["xui_email"])
                if old_trials:
                    async with self.db.transaction() as tx:
                        await tx.execute("DELETE FROM subscriptions WHERE user_id=?", (tg_id,))

            method = (
                str(self._panels_cache[sg_pid]["method"])
                if sg_pid > 0
                else self.inbound.method
            )
            email, password, sub_id = (
                await self._client_email(tg_id),
                generate_password(method),
                new_sub_id(),
            )
            quota = P.TRIAL_QUOTA_GB * GB
            expiry = -P.TRIAL_DAYS * MS_PER_DAY
            if sg_pid > 0:
                await self._replicate_extra_panels(
                    "add", tg_id=tg_id, email=email, password=password, sub_id=sub_id,
                    quota=quota, expiry_ms=expiry, limit_ip=1, comment="trial",
                    required_panel_ids={sg_pid},
                )
                if self._inbound is not None:
                    with contextlib.suppress(Exception):
                        await self.xui.add_client(self.inbound.id, self._spec(
                            tg_id, email, password, sub_id, quota, expiry, limit_ip=1,
                            comment="trial",
                        ))
            else:
                await self.xui.add_client(self.inbound.id, self._spec(
                    tg_id, email, password, sub_id, quota, expiry, limit_ip=1, comment="trial"))
                try:
                    await self._replicate_extra_panels(
                        "add", tg_id=tg_id, email=email, password=password, sub_id=sub_id,
                        quota=quota, expiry_ms=expiry, limit_ip=1, comment="trial",
                        required_panel_ids=set(),
                    )
                except PanelUnavailable:
                    with contextlib.suppress(XUIError):
                        await self.xui.delete_client(self.inbound.id, email)
                    raise
            async with self.db.transaction() as tx:
                cur = await tx.execute(
                    "INSERT INTO subscriptions(user_id, kind, xui_email, password, sub_id, plan_id,"
                    " quota_bytes, used_bytes, expiry_ms, enabled, created_at, panel_id, multi_server)"
                    " VALUES (?,?,?,?,?,?,?,0,?,1,?,?,0)",
                    (
                        tg_id, "trial", email, password, sub_id, "trial",
                        quota, expiry, to_ms(now), sg_pid,
                    ),
                )
                created_id = int(cur.lastrowid or 0)
                # Claim is recorded only after the key exists, so a panel failure lets them retry.
                await tx.execute("INSERT INTO trial_claims(user_id, claimed_at) VALUES (?,?)",
                                 (tg_id, to_ms(now)))
            await self.db.audit(tg_id, "trial_claim", email, None, to_ms(now))
            key = await self.get_key(tg_id, created_id)
            assert key is not None
            return key

    # ----- plans (shared by approve + admin grant)
    async def _apply_plan(
        self,
        tg_id: int,
        plan: Plan,
        *,
        target_sub_id: int | None = None,
        panel_id: int = 0,
    ) -> KeyView:
        """Create a new key (when target_sub_id==0 or user has no key) or extend an existing key."""
        await self._ensure_inbound()
        now_ms = self._now_ms()
        add_ms = plan.days * MS_PER_DAY
        if target_sub_id == 0:
            sub = None
        elif target_sub_id is not None and target_sub_id > 0:
            sub = await self._sub_row(tg_id, target_sub_id)
        else:
            sub = await self._sub_row(tg_id)

        ib = self.inbound
        enabled_extra_ids = {
            int(pid) for pid, panel in self._panels_cache.items() if panel["enabled"]
        }
        eff_panel_id = panel_id if panel_id in enabled_extra_ids else 0
        is_multi = int(plan.multi_server and bool(enabled_extra_ids))
        if sub is None:
            email, password, sub_id = (
                await self._client_email(tg_id),
                generate_password(ib.method),
                new_sub_id(),
            )
            expiry = -add_ms
            await self.xui.add_client(ib.id, self._spec(
                tg_id, email, password, sub_id, plan.quota_bytes, expiry, plan.devices,
                comment=plan.id))
            try:
                await self._replicate_extra_panels(
                    "add", tg_id=tg_id, email=email, password=password, sub_id=sub_id,
                    quota=plan.quota_bytes, expiry_ms=expiry, limit_ip=plan.devices, comment=plan.id,
                    required_panel_ids=(
                        enabled_extra_ids
                        if is_multi else ({eff_panel_id} if eff_panel_id > 0 else set())
                    ),
                )
            except PanelUnavailable:
                with contextlib.suppress(XUIError):
                    await self.xui.delete_client(ib.id, email)
                raise
            async with self.db.transaction() as tx:
                cur = await tx.execute(
                    "INSERT INTO subscriptions(user_id, kind, xui_email, password, sub_id, plan_id,"
                    " quota_bytes, used_bytes, expiry_ms, enabled, created_at, panel_id, multi_server)"
                    " VALUES (?,?,?,?,?,?,?,0,?,1,?,?,?)",
                    (
                        tg_id, "paid", email, password, sub_id, plan.id,
                        plan.quota_bytes, expiry, now_ms, eff_panel_id, is_multi,
                    ),
                )
                created_id = int(cur.lastrowid or 0)
            key = await self.get_key(tg_id, created_id)
            assert key is not None
            return key
        else:
            sub = await self._refresh_pending_expiry(sub)
            sub_row_id = int(sub["id"])
            was_trial = sub["kind"] == "trial"
            # Active paid keys extend from current expiry; trials and expired keys start now.
            base = sub["expiry_ms"] if (not was_trial and sub["expiry_ms"] > now_ms) else now_ms
            expiry = base + add_ms
            if sub["expiry_ms"] < 0:
                expiry = -add_ms if was_trial else sub["expiry_ms"] - add_ms
            # If extending a paid GB key with another GB plan, add the new GB balance!
            if plan.quota_bytes > 0 and not was_trial and int(sub["quota_bytes"]) > 0:
                new_quota = int(sub["quota_bytes"]) + plan.quota_bytes
            else:
                new_quota = plan.quota_bytes
            keys = set(sub.keys())
            cur_pid = int(sub["panel_id"]) if "panel_id" in keys and sub["panel_id"] is not None else 0
            raw_eff_pid = eff_panel_id if eff_panel_id > 0 else cur_pid
            eff_pid = raw_eff_pid if raw_eff_pid in enabled_extra_ids else 0
            spec = self._spec(
                tg_id, sub["xui_email"], sub["password"], sub["sub_id"], new_quota,
                expiry, plan.devices, comment=plan.id)
            try:
                await self.xui.update_client(ib.id, spec)
            except PanelAPIError:
                await self.xui.add_client(ib.id, spec)
            await self._replicate_extra_panels(
                "update", tg_id=tg_id, email=sub["xui_email"], password=sub["password"],
                sub_id=sub["sub_id"], quota=new_quota, expiry_ms=expiry,
                limit_ip=plan.devices, comment=plan.id,
                required_panel_ids=(
                    enabled_extra_ids
                    if is_multi else ({eff_pid} if eff_pid > 0 else set())
                ),
            )
            if was_trial:
                # Trial usage must not count against the paid plan.
                await self.xui.reset_traffic(ib.id, sub["xui_email"])
                await self._replicate_extra_panels("reset", email=sub["xui_email"])
            async with self.db.transaction() as tx:
                await tx.execute(
                    "UPDATE subscriptions SET kind='paid', plan_id=?, quota_bytes=?, expiry_ms=?,"
                    " enabled=1, notified_flags='', panel_id=?, multi_server=?,"
                    " used_bytes=CASE WHEN ? THEN 0 ELSE used_bytes END WHERE id=?",
                    (plan.id, new_quota, expiry, eff_pid, is_multi, int(was_trial), sub_row_id),
                )
            key = await self.get_key(tg_id, sub_row_id)
            assert key is not None
            return key

    async def grant_plan(
        self,
        admin_id: int,
        tg_id: int,
        plan_id: str,
        *,
        target_sub_id: int | None = None,
        panel_id: int = 0,
    ) -> KeyView:
        plan = get_plan(plan_id, exabyte=self.exabyte_plans)
        if plan is None:
            raise UnknownPlan()
        await self.ensure_user(tg_id)
        async with self._lock(tg_id):
            key = await self._apply_plan(
                tg_id, plan, target_sub_id=target_sub_id, panel_id=panel_id
            )
        await self.db.audit(
            admin_id,
            "grant_plan",
            str(tg_id),
            {"plan": plan_id, "target_sub_id": target_sub_id, "panel_id": panel_id},
            self._now_ms(),
        )
        return key

    # ----- orders
    async def _order(self, code: str) -> Order | None:
        row = await self.db.fetchone("SELECT * FROM orders WHERE code=?", (code,))
        return Order.from_row(row, exabyte=self.exabyte_plans) if row else None

    async def get_order(self, code: str) -> Order | None:
        return await self._order(code)

    async def open_order(self, tg_id: int) -> Order | None:
        row = await self.db.fetchone(
            "SELECT * FROM orders WHERE user_id=? AND state='pending_payment'", (tg_id,))
        return Order.from_row(row, exabyte=self.exabyte_plans) if row else None

    async def create_order(
        self,
        tg_id: int,
        plan_id: str,
        *,
        target_sub_id: int | None = None,
        panel_id: int = 0,
    ) -> Order:
        plan = get_plan(plan_id, exabyte=self.exabyte_plans)
        if plan is None:
            raise UnknownPlan()
        async with self._lock(tg_id):
            await self.expire_stale_orders(user_id=tg_id)
            existing = await self.open_order(tg_id)
            if existing:
                raise OpenOrderExists(code=existing.code)
            is_res = await self.is_reseller(tg_id)
            order_amount = plan.price_for(is_reseller=is_res)
            now = self._now_ms()
            for _ in range(5):  # retry on the (astronomically rare) code collision
                code = new_order_code()
                try:
                    async with self.db.transaction() as tx:
                        await tx.execute(
                            "INSERT INTO orders(code, user_id, plan_id, amount, state, created_at,"
                            " updated_at, target_sub_id, panel_id)"
                            " VALUES (?,?,?,?,'pending_payment',?,?,?,?)",
                            (code, tg_id, plan.id, order_amount, now, now, target_sub_id, panel_id),
                        )
                    break
                except aiosqlite.IntegrityError as e:
                    if "uq_orders_open_per_user" in str(e) or "orders.user_id" in str(e):
                        raise OpenOrderExists(code="?") from None
            order = await self._order(code)
            assert order is not None
            return order

    async def cancel_order(self, tg_id: int, code: str) -> None:
        async with self._lock(tg_id):
            n = await self.db.execute(
                "UPDATE orders SET state='cancelled', updated_at=? "
                "WHERE code=? AND user_id=? AND state IN (?,?)",
                (self._now_ms(), code, tg_id, *OPEN_STATES))
            if n == 0:
                raise OrderBadState()

    async def pay_order_with_balance(self, tg_id: int, code: str) -> tuple[Order, KeyView, int]:
        """Instant checkout for Resellers using wallet balance (resellers may go negative)."""
        await self._ensure_inbound()
        async with self._lock(tg_id):
            order = await self._order(code)
            if order is None or order.user_id != tg_id:
                raise OrderNotFound()
            if order.state != "pending_payment":
                raise OrderBadState()
            is_res = await self.is_reseller(tg_id)
            cur_bal = await self.get_balance(tg_id)
            if not is_res and cur_bal < order.amount:
                raise InsufficientBalance(required=order.amount, balance=cur_bal)
            kv = await self._apply_plan(
                tg_id,
                order.plan,
                target_sub_id=order.target_sub_id,
                panel_id=order.panel_id,
            )
            now = self._now_ms()
            new_bal = cur_bal - order.amount
            async with self.db.transaction() as tx:
                await tx.execute(
                    "UPDATE users SET balance_mmk=? WHERE telegram_id=?",
                    (new_bal, tg_id),
                )
                await tx.execute(
                    "UPDATE orders SET state='approved', screenshot_file_id='reseller-wallet',"
                    " target_sub_id=?, submitted_at=?, reviewed_at=?, reviewed_by=?, updated_at=?"
                    " WHERE code=?",
                    (kv.id, now, now, tg_id, now, code),
                )
        await self.db.audit(
            tg_id,
            "reseller_balance_pay",
            code,
            {"plan": order.plan_id, "amount": order.amount, "new_balance": new_bal, "key": kv.email},
            self._now_ms(),
        )
        updated_order = await self._order(code)
        assert updated_order is not None
        return updated_order, kv, new_bal

    async def reseller_extract_key(self, tg_id: int, plan_id: str) -> tuple[Order, KeyView, int]:
        """1-tap Reseller key extraction (supports 1-12 month plans & negative balance)."""
        await self._ensure_inbound()
        plan = get_plan(plan_id, exabyte=self.exabyte_plans, reseller=True)
        if plan is None:
            raise UnknownPlan()
        async with self._lock(tg_id):
            if not await self.is_reseller(tg_id):
                raise ServiceError("reseller_not_allowed")
            cur_bal = await self.get_balance(tg_id)
            amount = plan.price_for(is_reseller=True)
            kv = await self._apply_plan(tg_id, plan, target_sub_id=0, panel_id=0)
            now = self._now_ms()
            new_bal = cur_bal - amount
            code = new_order_code()
            for _ in range(5):
                try:
                    async with self.db.transaction() as tx:
                        await tx.execute(
                            "UPDATE users SET balance_mmk=? WHERE telegram_id=?",
                            (new_bal, tg_id),
                        )
                        await tx.execute(
                            "INSERT INTO orders(code, user_id, plan_id, amount, state,"
                            " screenshot_file_id, target_sub_id, panel_id,"
                            " created_at, submitted_at, reviewed_at, reviewed_by, updated_at)"
                            " VALUES (?,?,?,?,'approved','reseller-wallet',?,0,?,?,?,?,?)",
                            (code, tg_id, plan.id, amount, kv.id, now, now, now, tg_id, now),
                        )
                    break
                except aiosqlite.IntegrityError:
                    code = new_order_code()
        await self.db.audit(
            tg_id,
            "reseller_extract_key",
            code,
            {"plan": plan.id, "amount": amount, "new_balance": new_bal, "key": kv.email},
            self._now_ms(),
        )
        order = await self._order(code)
        assert order is not None
        return order, kv, new_bal

    async def list_reseller_history(self, tg_id: int, limit: int = 30) -> list[dict[str, Any]]:
        """Return extracted keys for a reseller with exact extraction time, cost, and key status."""
        await self._refresh_panels_cache()
        rows = await self.db.fetchall(
            "SELECT s.*, o.code AS order_code, o.amount AS order_amount "
            "FROM subscriptions s "
            "LEFT JOIN orders o ON o.user_id = s.user_id AND o.target_sub_id = s.id "
            "  AND o.state = 'approved' "
            "WHERE s.user_id = ? AND s.kind = 'paid' "
            "ORDER BY s.created_at DESC, s.id DESC LIMIT ?",
            (tg_id, limit),
        )
        now = self.now()
        out: list[dict[str, Any]] = []
        for r in rows:
            kv = self._view(r)
            plan = get_plan(kv.plan_id or "", exabyte=self.exabyte_plans, reseller=True)
            created_ms = int(r["created_at"] or 0)
            amt = (
                int(r["order_amount"])
                if r["order_amount"] is not None
                else (plan.reseller_price_mmk if plan else 0)
            )
            out.append({
                "key_id": kv.id,
                "order_code": r["order_code"] or "-",
                "email": kv.email,
                "plan_id": kv.plan_id or kv.kind,
                "plan_name": plan.name if plan else (kv.plan_id or kv.kind),
                "months": plan.months if plan else 0,
                "amount_mmk": amt,
                "amount_text": fmt_mmk(amt),
                "extracted_at_ms": created_ms,
                "extracted_at_text": fmt_date(created_ms) if created_ms else "-",
                "status": kv.status,
                "unlimited": kv.unlimited,
                "quota_bytes": kv.quota_bytes,
                "used_bytes": kv.used_bytes,
                "expiry_ms": kv.expiry_ms,
                "expiry_date": fmt_date(kv.expiry_ms),
                "days_left": days_left(kv.expiry_ms, now),
                "link": kv.link,
            })
        return out

    async def attach_screenshot(self, tg_id: int, code: str, file_id: str,
                                file_unique_id: str, *, is_admin: bool = False) -> Order:
        async with self._lock(tg_id):
            order = await self._order(code)
            if order is None or order.user_id != tg_id:
                raise OrderNotFound()
            if order.state not in OPEN_STATES:
                raise OrderBadState()
            dup = await self.db.fetchone(
                "SELECT code FROM orders WHERE screenshot_unique_id=? AND code<>?",
                (file_unique_id, code))
            if dup:
                if is_admin:
                    file_unique_id = f"{file_unique_id}-{code}"
                else:
                    raise DuplicateScreenshot()

            # Capture pre-order subscription state so if Admin marks Unpaid we can roll back.
            if order.target_sub_id == 0:
                old_sub = None
            elif order.target_sub_id is not None and order.target_sub_id > 0:
                old_sub = await self._sub_row(tg_id, order.target_sub_id)
            else:
                old_sub = await self._sub_row(tg_id)

            snap: dict[str, Any] = (
                {
                    "had_sub": True,
                    "sub_row_id": int(old_sub["id"]),
                    "kind": old_sub["kind"],
                    "xui_email": old_sub["xui_email"],
                    "password": old_sub["password"],
                    "sub_id": old_sub["sub_id"],
                    "plan_id": old_sub["plan_id"],
                    "quota_bytes": int(old_sub["quota_bytes"]),
                    "used_bytes": int(old_sub["used_bytes"]),
                    "expiry_ms": int(old_sub["expiry_ms"]),
                    "enabled": int(old_sub["enabled"]),
                    "panel_id": int(old_sub["panel_id"]) if "panel_id" in set(old_sub.keys()) else 0,
                    "multi_server": (
                        int(old_sub["multi_server"]) if "multi_server" in set(old_sub.keys()) else 0
                    ),
                    "optimistic": False,
                }
                if old_sub is not None
                else {"had_sub": False, "optimistic": False, "sub_row_id": None}
            )
            # Optimistically issue/extend the key right away so the customer gets instant access.
            try:
                issued = await self._apply_plan(
                    tg_id,
                    order.plan,
                    target_sub_id=order.target_sub_id,
                    panel_id=order.panel_id,
                )
                snap["optimistic"] = True
                snap["sub_row_id"] = issued.id
            except XUIError:
                log.warning("optimistic key issue deferred for order %s (panel unavailable)", code)

            now = self._now_ms()
            try:
                await self.db.execute(
                    "UPDATE orders SET screenshot_file_id=?, screenshot_unique_id=?,"
                    " prev_snapshot=?, state='awaiting_review', submitted_at=?, updated_at=?"
                    " WHERE code=?",
                    (file_id, file_unique_id, json.dumps(snap), now, now, code))
            except aiosqlite.IntegrityError:
                raise DuplicateScreenshot() from None
            order = await self._order(code)
            assert order is not None
            return order

    async def approve_order(self, code: str, admin_id: int) -> ReviewResult:
        order_row = await self.db.fetchone("SELECT * FROM orders WHERE code=?", (code,))
        if order_row is None:
            raise OrderNotFound()
        order = Order.from_row(order_row, exabyte=self.exabyte_plans)
        async with self._lock(order.user_id):
            now = self._now_ms()
            claimed = await self.db.execute(
                "UPDATE orders SET state='approved', reviewed_by=?, reviewed_at=?, updated_at=?"
                " WHERE code=? AND state='awaiting_review'", (admin_id, now, now, code))
            if not claimed:
                current = await self._order(code)
                assert current is not None
                if current.state == "approved":
                    return ReviewResult(current, await self.get_key(order.user_id), already=True)
                raise OrderBadState()

            snap = json.loads(order_row["prev_snapshot"] or "{}")
            sub_row_id = snap.get("sub_row_id")
            try:
                await self._ensure_inbound()
                sub = await self._sub_row(order.user_id, sub_row_id)
                if snap.get("optimistic") and sub is not None:
                    with contextlib.suppress(PanelAPIError):
                        sub = await self._refresh_pending_expiry(sub)
                    spec = self._spec(
                        order.user_id, sub["xui_email"], sub["password"], sub["sub_id"],
                        sub["quota_bytes"], sub["expiry_ms"], order.plan.devices,
                        enable=True, comment=order.plan.id,
                    )
                    try:
                        await self.xui.update_client(self.inbound.id, spec)
                    except PanelAPIError:
                        await self.xui.add_client(self.inbound.id, spec)
                    await self._replicate_extra_panels(
                        "update", tg_id=order.user_id, email=sub["xui_email"],
                        password=sub["password"], sub_id=sub["sub_id"],
                        quota=sub["quota_bytes"], expiry_ms=sub["expiry_ms"],
                        limit_ip=order.plan.devices, enable=True, comment=order.plan.id,
                    )
                    await self.db.execute(
                        "UPDATE subscriptions SET enabled=1 WHERE id=?", (int(sub["id"]),)
                    )
                    key = await self.get_key(order.user_id, int(sub["id"]))
                else:
                    key = await self._apply_plan(
                        order.user_id,
                        order.plan,
                        target_sub_id=order.target_sub_id,
                        panel_id=order.panel_id,
                    )
            except XUIError:
                await self.db.execute(
                    "UPDATE orders SET state='awaiting_review', reviewed_by=NULL, reviewed_at=NULL"
                    " WHERE code=?", (code,))
                raise
        await self.db.audit(admin_id, "order_approve", code,
                            {"user": order.user_id, "plan": order.plan_id}, now)
        final = await self._order(code)
        assert final is not None
        return ReviewResult(final, key, already=False)

    async def reject_order(self, code: str, admin_id: int, reason: str | None = None) -> ReviewResult:
        order_row = await self.db.fetchone("SELECT * FROM orders WHERE code=?", (code,))
        if order_row is None:
            raise OrderNotFound()
        order = Order.from_row(order_row)
        async with self._lock(order.user_id):
            now = self._now_ms()
            n = await self.db.execute(
                "UPDATE orders SET state='rejected', reviewed_by=?, reviewed_at=?, updated_at=?,"
                " reason=? WHERE code=? AND state IN (?,?)",
                (admin_id, now, now, reason, code, *OPEN_STATES))
            current = await self._order(code)
            assert current is not None
            if not n:
                if current.state == "rejected":
                    return ReviewResult(current, None, already=True)
                raise OrderBadState()

            # Roll back optimistic key if one was issued when screenshot was uploaded.
            snap = json.loads(order_row["prev_snapshot"] or "{}")
            if snap.get("optimistic"):
                sub_row_id = snap.get("sub_row_id")
                cur_sub = await self._sub_row(order.user_id, sub_row_id)
                if cur_sub is not None:
                    if not snap.get("had_sub"):
                        with contextlib.suppress(XUIError):
                            await self.xui.delete_client(self.inbound.id, cur_sub["xui_email"])
                        await self._replicate_extra_panels("delete", email=cur_sub["xui_email"])
                        await self.db.execute(
                            "DELETE FROM subscriptions WHERE id=?", (int(cur_sub["id"]),)
                        )
                    else:
                        with contextlib.suppress(XUIError):
                            await self.xui.update_client(
                                self.inbound.id,
                                self._spec(
                                    order.user_id, snap["xui_email"], snap["password"],
                                    snap["sub_id"], snap["quota_bytes"], snap["expiry_ms"],
                                    1, enable=bool(snap["enabled"]),
                                    comment=snap["plan_id"] or "",
                                ),
                            )
                        await self._replicate_extra_panels(
                            "update", tg_id=order.user_id, email=snap["xui_email"],
                            password=snap["password"], sub_id=snap["sub_id"],
                            quota=snap["quota_bytes"], expiry_ms=snap["expiry_ms"],
                            limit_ip=1, enable=bool(snap["enabled"]),
                            comment=snap["plan_id"] or "",
                        )
                        await self.db.execute(
                            "UPDATE subscriptions SET kind=?, plan_id=?, quota_bytes=?,"
                            " used_bytes=?, expiry_ms=?, enabled=?, panel_id=?, multi_server=?"
                            " WHERE id=?",
                            (
                                snap["kind"], snap["plan_id"], snap["quota_bytes"],
                                snap["used_bytes"], snap["expiry_ms"], snap["enabled"],
                                snap.get("panel_id", 0), snap.get("multi_server", 0),
                                int(cur_sub["id"]),
                            ),
                        )
        await self.db.audit(admin_id, "order_reject", code, {"reason": reason}, now)
        return ReviewResult(current, None, already=False)

    async def expire_stale_orders(self, user_id: int | None = None) -> list[Order]:
        cutoff = self._now_ms() - P.ORDER_EXPIRY_HOURS * 3_600_000
        # Only unpaid orders expire; ones with a screenshot wait for the admin.
        sql = "SELECT * FROM orders WHERE state='pending_payment' AND created_at < ?"
        params: tuple[Any, ...] = (cutoff,)
        if user_id is not None:
            sql += " AND user_id=?"
            params += (user_id,)
        rows = [Order.from_row(r) for r in await self.db.fetchall(sql, params)]
        for o in rows:
            await self.db.execute(
                "UPDATE orders SET state='expired', updated_at=? WHERE code=? AND"
                " state='pending_payment'", (self._now_ms(), o.code))
            o.state = "expired"
        return rows

    # ----- key regeneration
    async def regenerate_key(self, tg_id: int) -> KeyView:
        await self._ensure_inbound()
        async with self._lock(tg_id):
            sub = await self._sub_row(tg_id)
            if sub is None:
                raise NoKey()
            sub = await self._refresh_pending_expiry(sub)
            if sub["kind"] != "paid" or self._status(sub) != "active":
                raise RegenNotAllowed()
            now = self.now()
            last = sub["last_regenerated_at"]
            if last:
                next_at = from_ms(last) + timedelta(hours=P.REGENERATE_COOLDOWN_HOURS)
                if now < next_at:
                    raise RegenTooEarly(remaining=fmt_duration_my(next_at - now))
            password = generate_password(self.inbound.method)
            await self.xui.update_client(self.inbound.id, self._spec(
                tg_id, sub["xui_email"], password, sub["sub_id"], sub["quota_bytes"],
                sub["expiry_ms"], P.PAID_DEVICES, comment=sub["plan_id"] or ""))
            await self._replicate_extra_panels(
                "update", tg_id=tg_id, email=sub["xui_email"], password=password,
                sub_id=sub["sub_id"], quota=sub["quota_bytes"], expiry_ms=sub["expiry_ms"],
                limit_ip=P.PAID_DEVICES, comment=sub["plan_id"] or "",
            )
            async with self.db.transaction() as tx:
                await tx.execute(
                    "UPDATE subscriptions SET password=?, last_regenerated_at=? WHERE user_id=?",
                    (password, to_ms(now), tg_id))
            await self.db.audit(tg_id, "key_regenerate", sub["xui_email"], None, to_ms(now))
            key = await self.get_key(tg_id)
            assert key is not None
            return key

    # ----- background sync
    async def sync_usage(self) -> list[KeyView]:
        """Pull traffic for all clients across panels, store it, and disable expired clients.

        Returns the refreshed keys so the jobs module can decide on notifications.
        """
        if self._inbound is None:
            with contextlib.suppress(PanelUnavailable, PanelAuthError):
                await self._ensure_inbound()
        subscriptions = await self.db.fetchall("SELECT * FROM subscriptions")
        ib: Inbound | None = None
        stats: dict[str, Any] = {}
        if self._inbound is not None:
            try:
                ib = await self.xui.get_inbound(self.inbound.id)
                stats = traffic_from_stats(ib.client_stats)
            except (PanelUnavailable, PanelAuthError) as exc:
                log.warning("primary panel sync_usage skipped (%s)", exc)

        extra_stats: list[dict[str, Any]] = []
        for p in await self.db.fetchall("SELECT * FROM panels WHERE enabled=1 ORDER BY id"):
            with contextlib.suppress(Exception):
                c, eib = await self._get_extra_client(p)
                remote_ib = await c.get_inbound(eib.id)
                extra_stats.append(traffic_from_stats(remote_ib.client_stats))

        if ib is None and not extra_stats:
            return []

        now_ms = self._now_ms()
        refreshed: list[KeyView] = []
        for sub in subscriptions:
            async with self._lock(sub["user_id"]):
                current = await self._sub_row(sub["user_id"], sub["id"])
                # A purchase/admin action during the remote poll wins over stale traffic.
                if current is None or dict(current) != dict(sub):
                    continue
                email = sub["xui_email"]
                tr = stats.get(email)
                up_total = tr.up if tr else 0
                down_total = tr.down if tr else 0
                for es in extra_stats:
                    if etr := es.get(email):
                        up_total += etr.up
                        down_total += etr.down
                # 3X-UI converts a negative duration to a deadline on first traffic.
                # The earliest activated node starts the shared subscription clock.
                remote = [s[email] for s in [stats, *extra_stats] if email in s]
                activated = [t.expiry_ms for t in remote if t.expiry_ms > 0]
                expiry = int(sub["expiry_ms"])
                if expiry < 0 and activated:
                    expiry = min(activated)
                    await self.db.execute(
                        "UPDATE subscriptions SET expiry_ms=? WHERE id=? AND expiry_ms<0",
                        (expiry, sub["id"]),
                    )
                if expiry > 0 and any(t.expiry_ms != expiry for t in remote):
                    if ib is not None:
                        spec = self._spec(
                            sub["user_id"], email, sub["password"], sub["sub_id"],
                            sub["quota_bytes"], expiry, 1, enable=bool(sub["enabled"]),
                            comment=sub["plan_id"] or "",
                        )
                        with contextlib.suppress(Exception):
                            await self.xui.update_client(ib.id, spec)
                    await self._replicate_extra_panels(
                        "update", tg_id=sub["user_id"], email=email, password=sub["password"],
                        sub_id=sub["sub_id"], quota=sub["quota_bytes"], expiry_ms=expiry,
                        limit_ip=1, enable=bool(sub["enabled"]), comment=sub["plan_id"] or "",
                    )
                if tr is not None or extra_stats:
                    async with self.db.transaction() as tx:
                        await tx.execute("UPDATE subscriptions SET used_bytes=? WHERE id=?",
                                         (up_total + down_total, sub["id"]))
                        await tx.execute(
                            "INSERT INTO usage_snapshots(user_id, xui_email, up_bytes, down_bytes,"
                            " taken_at) VALUES (?,?,?,?,?)",
                            (sub["user_id"], email, up_total, down_total, now_ms))
                row = await self._sub_row(sub["user_id"], int(sub["id"]))
                assert row is not None
                # Belt and braces: make sure an expired or quota-exhausted client is disabled across panels.
                exhausted = bool(row["quota_bytes"] > 0 and row["used_bytes"] >= row["quota_bytes"])
                if (0 < row["expiry_ms"] <= now_ms or exhausted) and any(t.enable for t in remote):
                    await self.xui.update_client(ib.id, self._spec(
                        row["user_id"], email, row["password"], row["sub_id"],
                        row["quota_bytes"], row["expiry_ms"], 1, enable=False,
                        comment=row["plan_id"] or ""))
                    await self._replicate_extra_panels(
                        "update", tg_id=row["user_id"], email=email, password=row["password"],
                        sub_id=row["sub_id"], quota=row["quota_bytes"], expiry_ms=row["expiry_ms"],
                        limit_ip=1, enable=False, comment=row["plan_id"] or "",
                    )
                refreshed.append(self._view(row))
        return refreshed

    # ----- notifications (each event fires once per subscription lifecycle)
    async def collect_notifications(self) -> list[tuple[int, str, KeyView]]:
        """Return (user_id, event_name, key_view) for unsent alerts."""
        now_ms = self._now_ms()
        events: list[tuple[int, str, KeyView]] = []
        rows = await self.db.fetchall(
            "SELECT s.* FROM subscriptions s JOIN users u ON u.telegram_id=s.user_id "
            "WHERE u.blocked_bot=0 AND u.banned=0 AND s.enabled=1"
        )
        for row in rows:
            if row["expiry_ms"] < 0:
                continue
            flags = {f for f in (row["notified_flags"] or "").split(",") if f}
            kv = self._view(row)
            rem_ms = row["expiry_ms"] - now_ms
            if rem_ms <= 0 and "expired" not in flags:
                events.append((row["user_id"], "expired", kv))
            elif 0 < rem_ms <= MS_PER_DAY and "expiring_1d" not in flags:
                events.append((row["user_id"], "expiring_1d", kv))
            if row["quota_bytes"] > 0:
                ratio = row["used_bytes"] / row["quota_bytes"]
                if ratio >= 1.0 and "quota_100" not in flags:
                    events.append((row["user_id"], "quota_100", kv))
                elif ratio >= 0.8 and "quota_80" not in flags:
                    events.append((row["user_id"], "quota_80", kv))
        return events

    async def mark_notified(self, tg_id: int, event: str) -> None:
        row = await self._sub_row(tg_id)
        if not row:
            return
        flags = {f for f in (row["notified_flags"] or "").split(",") if f}
        flags.add(event)
        await self.db.execute(
            "UPDATE subscriptions SET notified_flags=? WHERE user_id=?",
            (",".join(sorted(flags)), tg_id),
        )

    async def mark_blocked(self, tg_id: int) -> None:
        await self.db.execute("UPDATE users SET blocked_bot=1 WHERE telegram_id=?", (tg_id,))

    # ----- admin operations (all audited)
    async def pending_orders(self) -> list[Order]:
        rows = await self.db.fetchall(
            "SELECT * FROM orders WHERE state='awaiting_review' ORDER BY submitted_at ASC"
        )
        return [Order.from_row(r) for r in rows]

    async def stats(self) -> dict[str, int]:
        now = self.now()
        now_ms = to_ms(now)
        day_ms = local_day_start_ms(now)
        month_ms = local_month_start_ms(now)
        u = await self.db.fetchone("SELECT COUNT(*) AS c FROM users")
        paid = await self.db.fetchone(
            "SELECT COUNT(*) AS c FROM subscriptions WHERE kind='paid' AND enabled=1"
            " AND (expiry_ms<0 OR expiry_ms>?)",
            (now_ms,),
        )
        trial = await self.db.fetchone(
            "SELECT COUNT(*) AS c FROM subscriptions WHERE kind='trial' AND enabled=1"
            " AND (expiry_ms<0 OR expiry_ms>?)"
            " AND (quota_bytes=0 OR used_bytes<quota_bytes)",
            (now_ms,),
        )
        pend = await self.db.fetchone(
            "SELECT COUNT(*) AS c FROM orders WHERE state='awaiting_review'"
        )
        rev_day = await self.db.fetchone(
            "SELECT COALESCE(SUM(amount),0) AS s FROM orders WHERE state='approved' AND reviewed_at>=?",
            (day_ms,),
        )
        rev_month = await self.db.fetchone(
            "SELECT COALESCE(SUM(amount),0) AS s FROM orders WHERE state='approved' AND reviewed_at>=?",
            (month_ms,),
        )
        return {
            "total_users": int(u["c"]) if u else 0,
            "active_paid": int(paid["c"]) if paid else 0,
            "active_trials": int(trial["c"]) if trial else 0,
            "pending_orders": int(pend["c"]) if pend else 0,
            "today_revenue": int(rev_day["s"]) if rev_day else 0,
            "month_revenue": int(rev_month["s"]) if rev_month else 0,
        }

    async def _client_email(self, tg_id: int) -> str:
        row = await self.db.fetchone("SELECT username FROM users WHERE telegram_id=?", (tg_id,))
        uname = str(row["username"]) if (row and row["username"]) else None
        return new_client_email(tg_id, uname)

    async def check_panels_health(self) -> list[dict[str, Any]]:
        """Probe primary and all enabled extra 3X-UI panels; returns status for admin alerting."""
        results: list[dict[str, Any]] = []
        # 1. Primary panel
        try:
            ib = await self._ensure_inbound()
            await self.xui.get_inbound(ib.id)
            results.append({
                "key": "panel:0",
                "name": "Primary Server",
                "host": self.server_host,
                "ok": True,
                "error": "",
            })
        except Exception as exc:
            results.append({
                "key": "panel:0",
                "name": "Primary Server",
                "host": self.server_host,
                "ok": False,
                "error": str(exc) or type(exc).__name__,
            })

        # 2. Enabled extra panels (e.g. Singapore sgsep)
        for p in await self.db.fetchall("SELECT * FROM panels WHERE enabled=1 ORDER BY id"):
            pid = int(p["id"])
            pname = str(p["name"] or f"Server {pid}")
            phost = str(p["server_host"] or "-")
            try:
                c, eib = await self._get_extra_client(p)
                await c.get_inbound(eib.id)
                results.append({
                    "key": f"panel:{pid}",
                    "name": pname,
                    "host": phost,
                    "ok": True,
                    "error": "",
                })
            except Exception as exc:
                results.append({
                    "key": f"panel:{pid}",
                    "name": pname,
                    "host": phost,
                    "ok": False,
                    "error": str(exc) or type(exc).__name__,
                })
        return results

    async def find_user(self, query: str) -> dict[str, Any] | None:
        q = query.strip().lstrip("@")
        if not q:
            return None
        u: aiosqlite.Row | None = None
        if q.isdigit():
            u = await self.db.fetchone("SELECT * FROM users WHERE telegram_id=?", (int(q),))
        else:
            u = await self.db.fetchone(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE", (q,)
            )
            if u is None:
                sub = await self.db.fetchone(
                    "SELECT user_id FROM subscriptions WHERE xui_email = ? COLLATE NOCASE "
                    "OR xui_email LIKE ? COLLATE NOCASE ORDER BY id DESC LIMIT 1",
                    (q, f"%{q}%"),
                )
                if sub is not None:
                    u = await self.db.fetchone(
                        "SELECT * FROM users WHERE telegram_id=?", (int(sub["user_id"]),)
                    )
            if u is None:
                u = await self.db.fetchone(
                    "SELECT * FROM users WHERE username LIKE ? COLLATE NOCASE "
                    "ORDER BY last_seen_at DESC LIMIT 1",
                    (f"%{q}%",),
                )
        if not u:
            return None
        uid = int(u["telegram_id"])
        oc = await self.db.fetchone("SELECT COUNT(*) AS c FROM orders WHERE user_id=?", (uid,))
        u_keys = set(u.keys())
        is_res = bool(u["is_reseller"]) if "is_reseller" in u_keys else False
        bal = int(u["balance_mmk"] or 0) if "balance_mmk" in u_keys else 0
        all_keys = await self.list_keys(uid)
        return {
            "user_id": uid,
            "username": u["username"] or "-",
            "banned": bool(u["banned"]),
            "is_reseller": is_res,
            "balance_mmk": bal,
            "balance_text": fmt_mmk(bal),
            "key": all_keys[-1] if all_keys else None,
            "keys": all_keys,
            "order_count": int(oc["c"]) if oc else 0,
        }

    async def admin_adjust_key(
        self, admin_id: int, tg_id: int, *, add_days: int = 0, add_gb: int = 0
    ) -> KeyView:
        await self._ensure_inbound()
        async with self._lock(tg_id):
            sub = await self._sub_row(tg_id)
            if sub is None:
                raise NoKey()
            sub = await self._refresh_pending_expiry(sub)
            now_ms = self._now_ms()
            base_exp = max(int(sub["expiry_ms"]), now_ms) if add_days > 0 else int(sub["expiry_ms"])
            new_exp = base_exp + add_days * MS_PER_DAY
            if sub["expiry_ms"] < 0:
                new_exp = min(-1, int(sub["expiry_ms"]) - add_days * MS_PER_DAY)
            cur_quota = int(sub["quota_bytes"])
            new_quota = cur_quota + add_gb * GB if (cur_quota > 0 and add_gb > 0) else cur_quota
            await self.xui.update_client(
                self.inbound.id,
                self._spec(
                    tg_id, sub["xui_email"], sub["password"], sub["sub_id"],
                    new_quota, new_exp, 1, enable=True, comment=sub["plan_id"] or "",
                ),
            )
            await self._replicate_extra_panels(
                "update", tg_id=tg_id, email=sub["xui_email"], password=sub["password"],
                sub_id=sub["sub_id"], quota=new_quota, expiry_ms=new_exp,
                limit_ip=1, enable=True, comment=sub["plan_id"] or "",
            )
            async with self.db.transaction() as tx:
                await tx.execute(
                    "UPDATE subscriptions SET expiry_ms=?, quota_bytes=?, enabled=1,"
                    " notified_flags='' WHERE user_id=?",
                    (new_exp, new_quota, tg_id),
                )
        await self.db.audit(
            admin_id, "admin_adjust_key", str(tg_id),
            {"add_days": add_days, "add_gb": add_gb}, self._now_ms(),
        )
        key = await self.get_key(tg_id)
        assert key is not None
        return key

    async def admin_set_key_enabled(self, admin_id: int, tg_id: int, enabled: bool) -> KeyView:
        await self._ensure_inbound()
        async with self._lock(tg_id):
            sub = await self._sub_row(tg_id)
            if sub is None:
                raise NoKey()
            sub = await self._refresh_pending_expiry(sub)
            await self.xui.update_client(
                self.inbound.id,
                self._spec(
                    tg_id, sub["xui_email"], sub["password"], sub["sub_id"],
                    int(sub["quota_bytes"]), int(sub["expiry_ms"]), 1,
                    enable=enabled, comment=sub["plan_id"] or "",
                ),
            )
            await self._replicate_extra_panels(
                "update", tg_id=tg_id, email=sub["xui_email"], password=sub["password"],
                sub_id=sub["sub_id"], quota=int(sub["quota_bytes"]),
                expiry_ms=int(sub["expiry_ms"]), limit_ip=1, enable=enabled,
                comment=sub["plan_id"] or "",
            )
            await self.db.execute(
                "UPDATE subscriptions SET enabled=? WHERE user_id=?", (int(enabled), tg_id)
            )
        await self.db.audit(
            admin_id, "suspend_key" if not enabled else "resume_key",
            str(tg_id), None, self._now_ms(),
        )
        key = await self.get_key(tg_id)
        assert key is not None
        return key

    async def admin_revoke_key(self, admin_id: int, tg_id: int) -> None:
        await self._ensure_inbound()
        async with self._lock(tg_id):
            sub = await self._sub_row(tg_id)
            if sub is None:
                raise NoKey()
            await self.xui.delete_client(self.inbound.id, sub["xui_email"])
            await self._replicate_extra_panels("delete", email=sub["xui_email"])
            async with self.db.transaction() as tx:
                await tx.execute("DELETE FROM subscriptions WHERE id=?", (int(sub["id"]),))
        await self.db.audit(admin_id, "admin_revoke_key", str(tg_id), None, self._now_ms())

    async def admin_edit_key_by_id(
        self,
        admin_id: int,
        key_id: int,
        *,
        set_days: int | None = None,
        add_days: int = 0,
        set_quota_gb: float | None = None,
        add_gb: int = 0,
        reset_used: bool = False,
        enabled: bool | None = None,
        kind: str | None = None,
        panel_id: int | None = None,
        multi_server: bool | None = None,
    ) -> KeyView:
        await self._ensure_inbound()
        sub = await self.db.fetchone("SELECT * FROM subscriptions WHERE id=?", (key_id,))
        if sub is None:
            raise NoKey()
        tg_id = int(sub["user_id"])
        async with self._lock(tg_id):
            sub = await self._sub_row(tg_id, key_id)
            if sub is None:
                raise NoKey()
            sub = await self._refresh_pending_expiry(sub)
            now_ms = self._now_ms()
            if set_days is not None:
                new_exp = now_ms + max(0, int(set_days)) * MS_PER_DAY
            elif add_days != 0:
                base_exp = max(int(sub["expiry_ms"]), now_ms) if add_days > 0 else int(sub["expiry_ms"])
                new_exp = base_exp + add_days * MS_PER_DAY
            else:
                new_exp = int(sub["expiry_ms"])
            if sub["expiry_ms"] < 0:
                if set_days is not None:
                    new_exp = -max(1, int(set_days)) * MS_PER_DAY
                elif add_days:
                    new_exp = min(-1, int(sub["expiry_ms"]) - add_days * MS_PER_DAY)

            if set_quota_gb is not None:
                new_quota = int(round(float(set_quota_gb) * GB)) if set_quota_gb > 0 else 0
            elif add_gb != 0:
                cur_quota = int(sub["quota_bytes"])
                new_quota = max(0, cur_quota + add_gb * GB) if cur_quota > 0 else max(0, add_gb * GB)
            else:
                new_quota = int(sub["quota_bytes"])

            new_used = 0 if reset_used else int(sub["used_bytes"])
            new_enabled = bool(sub["enabled"]) if enabled is None else bool(enabled)
            new_kind = kind if kind in ("paid", "trial") else str(sub["kind"])
            keys_set = set(sub.keys())
            cur_pid = int(sub["panel_id"]) if "panel_id" in keys_set else 0
            cur_ms = bool(sub["multi_server"]) if "multi_server" in keys_set else False
            new_pid = cur_pid if panel_id is None else int(panel_id)
            new_ms = cur_ms if multi_server is None else bool(multi_server)

            await self.xui.update_client(
                self.inbound.id,
                self._spec(
                    tg_id, sub["xui_email"], sub["password"], sub["sub_id"],
                    new_quota, new_exp, 1, enable=new_enabled, comment=sub["plan_id"] or "",
                ),
            )
            if reset_used:
                with contextlib.suppress(Exception):
                    await self.xui.reset_traffic(self.inbound.id, sub["xui_email"])
                await self._replicate_extra_panels("reset", email=sub["xui_email"])
            await self._replicate_extra_panels(
                "update", tg_id=tg_id, email=sub["xui_email"], password=sub["password"],
                sub_id=sub["sub_id"], quota=new_quota, expiry_ms=new_exp,
                limit_ip=1, enable=new_enabled, comment=sub["plan_id"] or "",
            )
            async with self.db.transaction() as tx:
                await tx.execute(
                    "UPDATE subscriptions SET kind=?, expiry_ms=?, quota_bytes=?, used_bytes=?,"
                    " enabled=?, panel_id=?, multi_server=?, notified_flags='' WHERE id=?",
                    (
                        new_kind, new_exp, new_quota, new_used,
                        int(new_enabled), new_pid, int(new_ms), key_id,
                    ),
                )
        await self.db.audit(
            admin_id, "admin_edit_key", str(key_id),
            {
                "user_id": tg_id,
                "set_days": set_days,
                "add_days": add_days,
                "set_quota_gb": set_quota_gb,
                "reset_used": reset_used,
                "enabled": enabled,
                "kind": kind,
                "panel_id": panel_id,
                "multi_server": multi_server,
            },
            self._now_ms(),
        )
        key = await self.get_key(tg_id, key_id)
        assert key is not None
        return key

    async def admin_delete_key_by_id(self, admin_id: int, key_id: int) -> None:
        await self._ensure_inbound()
        sub = await self.db.fetchone("SELECT * FROM subscriptions WHERE id=?", (key_id,))
        if sub is None:
            raise NoKey()
        tg_id = int(sub["user_id"])
        async with self._lock(tg_id):
            with contextlib.suppress(Exception):
                await self.xui.delete_client(self.inbound.id, sub["xui_email"])
            await self._replicate_extra_panels("delete", email=sub["xui_email"])
            async with self.db.transaction() as tx:
                await tx.execute("DELETE FROM subscriptions WHERE id=?", (key_id,))
        await self.db.audit(admin_id, "admin_delete_key", str(key_id), {"user_id": tg_id}, self._now_ms())

    # ----- multi-panel 3X-UI management
    async def list_panels(self) -> list[dict[str, Any]]:
        ib = await self._ensure_inbound()
        out: list[dict[str, Any]] = [
            {
                "id": 0,
                "name": "Server 1 (Primary)",
                "server_host": self.server_host,
                "inbound_remark": self.inbound_remark,
                "inbound_id": ib.id,
                "port": ib.port,
                "method": ib.method,
                "enabled": True,
                "is_primary": True,
            }
        ]
        for r in await self.db.fetchall("SELECT * FROM panels ORDER BY id"):
            out.append({
                "id": int(r["id"]),
                "name": r["name"],
                "server_host": r["server_host"],
                "inbound_remark": r["inbound_remark"],
                "inbound_id": int(r["inbound_id"]),
                "port": int(r["port"]),
                "method": r["method"],
                "enabled": bool(r["enabled"]),
                "is_primary": False,
            })
        return out

    async def add_panel(
        self,
        admin_id: int,
        *,
        name: str,
        base_url: str,
        username: str,
        password: str,
        server_host: str,
        inbound_remark: str = "exabytetgbot",
        verify_tls: bool = False,
        client_override: XUIClient | None = None,
    ) -> dict[str, Any]:
        client = client_override or XUIClient(
            base_url, username, password, verify_tls=verify_tls
        )
        ib = await client.find_inbound(inbound_remark)
        ib.validate()
        now_ms = self._now_ms()
        async with self.db.transaction() as tx:
            cur = await tx.execute(
                "INSERT INTO panels(name, base_url, username, password, verify_tls,"
                " inbound_remark, server_host, inbound_id, port, method, server_key,"
                " enabled, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,1,?)",
                (
                    name, base_url, username, password, int(verify_tls),
                    inbound_remark, server_host, ib.id, ib.port, ib.method,
                    ib.server_key, now_ms,
                ),
            )
            pid = int(cur.lastrowid or 0)
        self._extra_xui[pid] = client
        await self._refresh_panels_cache()

        # Sync all existing active keys onto this new panel so key combinations work right away.
        for sub in await self.db.fetchall("SELECT * FROM subscriptions"):
            with contextlib.suppress(Exception):
                await client.add_client(
                    ib.id,
                    ClientSpec(
                        email=sub["xui_email"],
                        password=sub["password"],
                        method=client_method_for(ib.method),
                        total_bytes=int(sub["quota_bytes"]),
                        expiry_ms=int(sub["expiry_ms"]),
                        limit_ip=1,
                        enable=bool(sub["enabled"]) and (sub["kind"] != "trial" or not self.trial_host or server_host == self.trial_host),
                        tg_id=int(sub["user_id"]),
                        sub_id=sub["sub_id"],
                        comment=sub["plan_id"] or "",
                    ),
                )
        await self.db.audit(
            admin_id, "add_panel", str(pid),
            {"name": name, "server_host": server_host, "port": ib.port}, now_ms,
        )
        return (await self.list_panels())[-1]

    async def toggle_panel(self, admin_id: int, panel_id: int, enabled: bool) -> None:
        await self.db.execute(
            "UPDATE panels SET enabled=? WHERE id=?", (int(enabled), panel_id)
        )
        await self._refresh_panels_cache()
        await self.db.audit(
            admin_id, "toggle_panel", str(panel_id), {"enabled": enabled}, self._now_ms()
        )

    async def delete_panel(self, admin_id: int, panel_id: int) -> None:
        if client := self._extra_xui.pop(panel_id, None):
            with contextlib.suppress(Exception):
                await client.aclose()
        await self.db.execute("DELETE FROM panels WHERE id=?", (panel_id,))
        await self._refresh_panels_cache()
        await self.db.audit(admin_id, "delete_panel", str(panel_id), None, self._now_ms())

    async def admin_set_banned(self, admin_id: int, tg_id: int, banned: bool) -> None:
        await self.db.execute(
            "UPDATE users SET banned=? WHERE telegram_id=?", (int(banned), tg_id)
        )
        await self.db.audit(
            admin_id, "ban_user" if banned else "unban_user", str(tg_id), None, self._now_ms()
        )

    async def is_maintenance(self) -> bool:
        return (await self.db.get_setting("maintenance", "0")) == "1"

    async def toggle_maintenance(self, admin_id: int) -> bool:
        new_val = not (await self.is_maintenance())
        await self.db.set_setting("maintenance", "1" if new_val else "0")
        await self.db.audit(
            admin_id, "maintenance_toggle", None, {"enabled": new_val}, self._now_ms()
        )
        return new_val

    async def broadcast_recipients(self) -> list[int]:
        rows = await self.db.fetchall(
            "SELECT telegram_id FROM users WHERE blocked_bot=0 AND banned=0 ORDER BY telegram_id"
        )
        return [int(r["telegram_id"]) for r in rows]

    async def export_orders_csv(self, admin_id: int) -> bytes:
        rows = await self.db.fetchall("SELECT * FROM orders ORDER BY created_at DESC")
        buf = io.StringIO()
        writer = csv.writer(buf)
        cols = [
            "code", "user_id", "plan_id", "amount", "state",
            "reviewed_by", "reason", "created_at", "submitted_at", "reviewed_at",
        ]
        writer.writerow(cols)
        for r in rows:
            writer.writerow([r[c] for c in cols])
        await self.db.audit(
            admin_id, "export_orders_csv", None, {"rows": len(rows)}, self._now_ms()
        )
        return buf.getvalue().encode("utf-8")

