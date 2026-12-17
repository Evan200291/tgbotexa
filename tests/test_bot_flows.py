"""End-to-end bot handler, payment, admin, and background job tests with a mocked Telegram Bot."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import (
    AnswerCallbackQuery,
    SendAnimation,
    SendDocument,
    SendMessage,
    SendPhoto,
    TelegramMethod,
)
from aiogram.types import (
    Chat,
    Message,
    PhotoSize,
    Update,
    User,
)

from exabyte_bot.config import Settings
from exabyte_bot.jobs import run_backup_once, run_sync_and_notify_once
from exabyte_bot.main import build_dispatcher
from exabyte_bot.service import Service
from exabyte_bot.strings import HEADER, S
from exabyte_bot.util import GB
from tests.conftest import ADMIN, USER

# Fake token solely for aiogram's format check (never touches network).
FAKE_BOT_TOKEN = "123456789:AA" + "B" * 33  # secret-check: ignore


class RecordingSession(BaseSession):
    """Captures every Telegram API call in memory without network access."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod[Any]] = []
        self.forbidden_users: set[int] = set()
        self._msg_id = 100

    async def close(self) -> None:
        pass

    async def stream_content(self, *args: Any, **kwargs: Any):  # pragma: no cover
        yield b""

    async def make_request(
        self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None  # noqa: ASYNC109
    ) -> Any:
        self.calls.append(method)
        chat_id = getattr(method, "chat_id", None)
        if isinstance(chat_id, int) and chat_id in self.forbidden_users:
            raise TelegramForbiddenError(method=method, message="Forbidden: bot was blocked by the user")
        if isinstance(method, AnswerCallbackQuery):
            return True
        if isinstance(method, SendMessage | SendPhoto | SendDocument | SendAnimation):
            self._msg_id += 1
            cid = int(chat_id) if isinstance(chat_id, int) else USER
            return Message(
                message_id=self._msg_id,
                date=datetime(2026, 1, 1),
                chat=Chat(id=cid, type="private"),
                text=getattr(method, "text", None),
                caption=getattr(method, "caption", None),
            )
        return True

    def sent_to(self, chat_id: int) -> list[TelegramMethod[Any]]:
        return [
            c for c in self.calls
            if getattr(c, "chat_id", None) == chat_id
        ]

    def last_text(self, chat_id: int) -> str:
        items = self.sent_to(chat_id)
        assert items, f"No messages sent to {chat_id}"
        last = items[-1]
        return getattr(last, "text", None) or getattr(last, "caption", None) or ""


def _make_harness(svc: Service, tmp_path, *, rate_limit_sec: float = 0.0):
    settings = Settings(
        _env_file=None,
        admin_ids=[ADMIN],
        kbz_number="09000000000",  # secret-check: ignore
        kbz_name="Test Owner",
        bot_domain="tgbot.lhpvpn.online",
        data_dir=tmp_path,
    )
    session = RecordingSession()
    bot = Bot(token=FAKE_BOT_TOKEN, session=session)
    dp = build_dispatcher(svc, settings, rate_limit_sec=rate_limit_sec)
    seq = 0

    def _u(uid: int) -> User:
        return User(
            id=uid,
            is_bot=False,
            first_name="Admin" if uid == ADMIN else "Alice",
            username="admin" if uid == ADMIN else "alice",
        )

    async def send_text(uid: int, text: str) -> None:
        nonlocal seq
        seq += 1
        upd = Update(
            update_id=seq,
            message=Message(
                message_id=seq,
                date=datetime(2026, 1, 1),
                chat=Chat(id=uid, type="private"),
                from_user=_u(uid),
                text=text,
            ),
        )
        await dp.feed_update(bot, upd)

    async def send_photo(uid: int, file_id: str = "fid-1", unique_id: str = "uid-1") -> None:
        nonlocal seq
        seq += 1
        upd = Update(
            update_id=seq,
            message=Message(
                message_id=seq,
                date=datetime(2026, 1, 1),
                chat=Chat(id=uid, type="private"),
                from_user=_u(uid),
                photo=[
                    PhotoSize(
                        file_id=file_id, file_unique_id=unique_id, width=800, height=600
                    )
                ],
            ),
        )
        await dp.feed_update(bot, upd)

    async def tap(uid: int, data: str) -> None:
        nonlocal seq
        seq += 1
        from aiogram.types import CallbackQuery

        msg = Message(
            message_id=seq,
            date=datetime(2026, 1, 1),
            chat=Chat(id=uid, type="private"),
            from_user=_u(uid),
            text="menu",
        )
        upd = Update(
            update_id=seq,
            callback_query=CallbackQuery(
                id=f"cb-{seq}",
                from_user=_u(uid),
                chat_instance="ci",
                message=msg,
                data=data,
            ),
        )
        await dp.feed_update(bot, upd)

    return bot, session, settings, send_text, send_photo, tap


async def test_start_help_myid_and_menus(svc: Service, tmp_path):
    _, session, _, send_text, _, tap = _make_harness(svc, tmp_path)

    await send_text(USER, "/start")
    sent = session.sent_to(USER)
    assert len(sent) == 1
    welcome = sent[-1]
    assert isinstance(welcome, SendMessage)
    assert HEADER in welcome.text
    assert "Exabyte VPN Service" in welcome.text
    assert "5GB" in welcome.text
    btn_texts = [b.text for row in welcome.reply_markup.keyboard for b in row]
    assert "💶 Plan ဝယ်မည်" in btn_texts
    assert "💬 Admin နှင့်စကားပြောမည်" in btn_texts
    assert all("ကျွန်ုပ်၏ Key" not in txt for txt in btn_texts)

    await send_text(USER, "/help")
    assert "အသုံးပြုပုံ" in session.last_text(USER)

    await send_text(USER, "/myid")
    assert str(USER) in session.last_text(USER)

    for route in ["nav:guide", "guide:android", "guide:ios", "guide:desktop"]:
        before_count = len(session.sent_to(USER))
        await tap(USER, route)
        recent = session.sent_to(USER)[before_count:]
        assert len(recent) == 1
        assert isinstance(recent[0], SendPhoto)
        assert "Confirm / Add server" in recent[0].caption
        assert "Hiddify" not in recent[0].caption
        assert any(
            b.callback_data == "download:apk"
            for row in recent[0].reply_markup.inline_keyboard for b in row
        )

    await tap(USER, "nav:support")
    assert "အကူအညီ" in session.last_text(USER)

    await send_text(USER, "random unknown text")
    assert S["unknown_message"] in session.last_text(USER)


async def test_trial_claim_key_and_usage_via_bot(svc: Service, tmp_path, panel):
    _, session, _, _, _, tap = _make_harness(svc, tmp_path)

    await tap(USER, "nav:key")
    assert S["no_key"] in session.last_text(USER)

    await tap(USER, "nav:trial")
    last = session.sent_to(USER)[-1]
    assert isinstance(last, SendMessage)
    assert "ss://" in (last.text or "")

    kv = await svc.get_key(USER)
    assert kv is not None
    panel.add_usage(kv.email, down=2 * GB)
    await svc.sync_usage()

    await tap(USER, "nav:usage")
    usage_txt = session.last_text(USER)
    assert "40%" in usage_txt and "▰" in usage_txt

    # Early reclaim shows Burmese countdown
    await tap(USER, "nav:trial")
    assert "ထပ်ယူနိုင်ပါမည်" in session.last_text(USER)


async def test_full_payment_and_admin_approval_flow(svc: Service, tmp_path):
    _, session, _, send_text, send_photo, tap = _make_harness(svc, tmp_path)

    await tap(USER, "nav:plans")
    plans_msg = session.sent_to(USER)[-1]
    plans_txt = plans_msg.text or ""
    assert "5,000 ကျပ်" in plans_txt and "14,000 ကျပ်" in plans_txt and "28,000 ကျပ်" in plans_txt
    assert "650GB" in plans_txt and "<s>" not in plans_txt
    plan_btns = [b.text for row in plans_msg.reply_markup.inline_keyboard for b in row]
    assert all("💳" not in b and "ကျပ်" not in b for b in plan_btns)

    await tap(USER, "plan:vpn_3m")
    ord_txt = session.last_text(USER)
    assert "KBZPay:" in ord_txt and "<code>09000000000</code>" in ord_txt
    assert "WavePay:" in ord_txt
    order = await svc.open_order(USER)
    assert order is not None

    # Sending text while waiting for screenshot prompts for a photo
    await send_text(USER, "here is text")
    assert "Screenshot ပုံ" in session.last_text(USER)

    # Upload screenshot -> user IMMEDIATELY receives their clean VPN key card, and admin gets photo + buttons
    await send_photo(USER, file_id="shot-fid", unique_id="shot-uid-1")
    instant_msg = session.sent_to(USER)[-1]
    assert isinstance(instant_msg, SendMessage)
    assert "ss://" in (instant_msg.text or "") and order.code in (instant_msg.text or "")
    admin_msg = session.sent_to(ADMIN)[-1]
    assert isinstance(admin_msg, SendPhoto) and order.code in (admin_msg.caption or "")

    # Admin can suspend and resume the key directly from the order card
    await tap(ADMIN, f"adm:uact:suspend:{USER}")
    assert (await svc.get_key(USER)).status == "disabled"
    await tap(ADMIN, f"adm:uact:resume:{USER}")
    assert (await svc.get_key(USER)).status == "active"

    # Admin can open the Edit Key card and send a direct message to the user
    await tap(ADMIN, f"adm:editkey:{USER}")
    assert str(USER) in session.last_text(ADMIN)
    await tap(ADMIN, f"adm:msg:{USER}")
    await send_text(ADMIN, "မင်္ဂလာပါ သင့်အော်ဒါ စစ်ဆေးပြီးပါပြီ")
    assert "မင်္ဂလာပါ သင့်အော်ဒါ စစ်ဆေးပြီးပါပြီ" in session.last_text(USER)

    # Non-admin trying to forge approve callback is blocked by AdminOnly filter
    await tap(USER, f"adm:ap:{order.code}")
    assert (await svc.get_order(order.code)).state == "awaiting_review"

    # Admin taps Paid (Approve) -> order is marked approved
    await tap(ADMIN, f"adm:ap:{order.code}")
    assert (await svc.get_order(order.code)).state == "approved"
    user_last = session.sent_to(USER)[-1]
    assert isinstance(user_last, SendMessage)
    assert S["order_approved"] in (user_last.text or "")

    # Paid user can view Unlimited usage and regenerate key
    await tap(USER, "nav:usage")
    assert "Unlimited" in session.last_text(USER)
    await tap(USER, "key:regen")
    assert S["regen_ok"] in session.last_text(USER)


async def test_reject_order_with_reason_and_panel_down_retry(svc: Service, tmp_path, transport):
    bot, session, _, send_text, send_photo, tap = _make_harness(svc, tmp_path)

    await tap(USER, "plan:vpn_1m")
    o1 = await svc.open_order(USER)
    await send_photo(USER, file_id="f1", unique_id="u1")
    assert await svc.get_key(USER) is not None  # optimistic key issued immediately

    # Admin rejects (Unpaid) with a custom reason -> optimistic key is rolled back
    await tap(ADMIN, f"adm:rj:{o1.code}")
    await send_text(ADMIN, "ငွေပမာဏ မမှန်ပါ")
    assert "ငွေပမာဏ မမှန်ပါ" in session.last_text(USER)
    assert await svc.get_key(USER) is None

    # New order -> panel goes down when admin taps Approve -> queued and auto-retried by jobs
    await tap(USER, "plan:vpn_1m")
    o2 = await svc.open_order(USER)
    await send_photo(USER, file_id="f2", unique_id="u2")

    transport.fail_next = 99
    await tap(ADMIN, f"adm:ap:{o2.code}")
    assert (await svc.get_order(o2.code)).state == "awaiting_review"
    assert o2.code in (await svc.db.get_setting("retry_approvals", "") or "")

    transport.fail_next = 0
    await run_sync_and_notify_once(svc, bot)
    assert (await svc.get_order(o2.code)).state == "approved"
    assert (await svc.db.get_setting("retry_approvals", "")) == ""


async def test_admin_panel_features_and_maintenance(svc: Service, tmp_path):
    _, session, _, send_text, _, tap = _make_harness(svc, tmp_path)

    await send_text(USER, "/start")
    await tap(USER, "nav:trial")

    await send_text(ADMIN, "/admin")
    assert "Admin Panel" in session.last_text(ADMIN)

    await tap(ADMIN, "adm:stats")
    assert "Exabyte စာရင်းချုပ်" in session.last_text(ADMIN)

    await tap(ADMIN, "adm:find")
    await send_text(ADMIN, "@alice")
    assert str(USER) in session.last_text(ADMIN)

    # Add 7 days and 5 GB
    await tap(ADMIN, f"adm:uact:add7d:{USER}")
    await tap(ADMIN, f"adm:uact:add5g:{USER}")
    kv = await svc.get_key(USER)
    assert kv.quota_bytes == 10 * GB

    # Ban and unban
    await tap(ADMIN, f"adm:uact:ban:{USER}")
    await send_text(USER, "/start")
    assert S["banned"] in session.last_text(USER)
    await tap(ADMIN, f"adm:uact:unban:{USER}")

    # Maintenance mode blocks regular users but not admin
    await tap(ADMIN, "adm:maint")
    await send_text(USER, "/start")
    assert S["maintenance"] in session.last_text(USER)
    await tap(ADMIN, "adm:maint")

    # CSV export
    await tap(ADMIN, "adm:csv")
    assert isinstance(session.sent_to(ADMIN)[-1], SendDocument)

    # Broadcast preview + confirm
    await tap(ADMIN, "adm:bcast")
    await send_text(ADMIN, "မင်္ဂလာပါ သတင်းအသစ်")
    assert "ပို့မည့်စာ နမူနာ" in session.last_text(ADMIN)
    await tap(ADMIN, "adm:bcast_go")
    assert "မင်္ဂလာပါ သတင်းအသစ်" in session.last_text(USER)


async def test_background_jobs_notifications_expiry_and_backup(
    svc: Service, tmp_path, panel, clock
):
    bot, session, settings, send_text, _, tap = _make_harness(svc, tmp_path)
    await send_text(USER, "/start")
    await tap(USER, "nav:trial")
    kv = await svc.get_key(USER)

    # 80% trial usage notification (sent once)
    panel.add_usage(kv.email, down=int(4.1 * GB))
    await run_sync_and_notify_once(svc, bot)
    assert "80%" in session.last_text(USER)
    count_before = len(session.sent_to(USER))
    await run_sync_and_notify_once(svc, bot)
    assert len(session.sent_to(USER)) == count_before  # not duplicated

    # 100% trial usage notification
    panel.add_usage(kv.email, down=1 * GB)
    await run_sync_and_notify_once(svc, bot)
    assert "ကုန်သွားပါပြီ" in session.last_text(USER)

    # 1 day before expiry notification
    clock.advance(days=6, hours=2)
    await run_sync_and_notify_once(svc, bot)
    assert "1 ရက်သာ" in session.last_text(USER)

    # On expiry notification + stale order auto-expiry
    await tap(USER, "plan:vpn_1m")
    stale = await svc.open_order(USER)
    clock.advance(days=2)
    await run_sync_and_notify_once(svc, bot)
    texts = [
        getattr(m, "text", "") or "" for m in session.sent_to(USER)
    ]
    assert any("သက်တမ်းကုန်သွားပါပြီ" in x for x in texts)
    assert any(stale.code in x for x in texts)

    # Nightly backup creates sqlite file and sends document to admin
    await run_backup_once(svc, bot, settings)
    assert isinstance(session.sent_to(ADMIN)[-1], SendDocument)
    assert list((tmp_path / "backups").glob("exabyte-*.sqlite3"))


@pytest.mark.asyncio
async def test_new_user_alert_to_admin(svc: Service, tmp_path):
    _, session, _, send_text, _, _ = _make_harness(svc, tmp_path)
    new_uid = 777666555
    admin_before = len(session.sent_to(ADMIN))

    await send_text(new_uid, "/start")
    await asyncio.sleep(0.05)

    admin_after = session.sent_to(ADMIN)[admin_before:]
    assert any("အသုံးပြုသူအသစ် စတင်အသုံးပြုပါသည်!" in (getattr(m, "text", "") or "") for m in admin_after)
    assert any(str(new_uid) in (getattr(m, "text", "") or "") for m in admin_after)

    # Subsequent messages from the same user must NOT re-alert
    admin_count = len(session.sent_to(ADMIN))
    await send_text(new_uid, "/start")
    await asyncio.sleep(0.05)
    assert len(session.sent_to(ADMIN)) == admin_count


def test_strings_are_myanmar_unicode_not_zawgyi():
    # Zawgyi-only codepoints like U+105A..U+1097 used in medial positions or U+1033/U+1034
    zawgyi_markers = {"\u1033", "\u1034", "\u1060", "\u1061", "\u1062", "\u1063", "\u1064"}
    for key, val in S.items():
        assert not (set(val) & zawgyi_markers), f"Possible Zawgyi in {key}"


async def test_multi_key_purchase_and_admin_unlimited_keys(svc: Service, tmp_path):
    _, session, _, send_text, send_photo, tap = _make_harness(svc, tmp_path)

    await send_text(USER, "/start")
    # 1) User buys Key #1
    await tap(USER, "plan:vpn_1m")
    await send_photo(USER, file_id="shot-1", unique_id="uniq-1")
    keys_after_1 = await svc.list_keys(USER)
    assert len(keys_after_1) == 1
    k1 = keys_after_1[0]

    # 2) Immediately (while order #1 is still awaiting_review), user clicks a plan -> asked new vs extend
    await tap(USER, "plan:vpn_3m")
    assert "အတွက် ရွေးချယ်ပါ" in session.last_text(USER)

    # User chooses to buy a brand-new 2nd key (target_sub_id=0)
    await tap(USER, "pmode:vpn_3m:0")
    await send_photo(USER, file_id="shot-2", unique_id="uniq-2")
    keys_after_2 = await svc.list_keys(USER)
    assert len(keys_after_2) == 2

    # 3) User chooses to extend Key #1
    await tap(USER, "plan:vpn_1m")
    await tap(USER, f"pmode:vpn_1m:{k1.id}")
    await send_photo(USER, file_id="shot-3", unique_id="uniq-3")
    k1_updated = await svc.get_key(USER, k1.id)
    assert k1_updated is not None and k1_updated.expiry_ms == k1.expiry_ms * 2

    # 4) Admin can take out unlimited trial keys and paid keys without cooldown or screenshot
    await tap(ADMIN, "nav:trial")
    await tap(ADMIN, "nav:trial")
    assert len(await svc.list_keys(ADMIN)) == 2

    await tap(ADMIN, "adm:takekey")
    await tap(ADMIN, "adm:tkplan:vpn_gb_1m")
    assert len(await svc.list_keys(ADMIN)) == 3

    await tap(ADMIN, "plan:vpn_1m")
    await tap(ADMIN, "pmode:vpn_1m:0")
    adm_ord = await svc.open_order(ADMIN)
    assert adm_ord is not None
    await tap(ADMIN, f"ord:adm_take:{adm_ord.code}")
    assert len(await svc.list_keys(ADMIN)) == 4


async def test_reseller_admin_setup_and_balance_purchase(svc: Service, tmp_path):
    _, session, _, send_text, _, tap = _make_harness(svc, tmp_path)

    reseller_id = 333444555
    # Admin adds reseller by Telegram ID with 0 starting balance via Bot Admin UI
    await send_text(ADMIN, "/admin")
    await tap(ADMIN, "adm:resellers")
    await tap(ADMIN, "adm:res_add")
    await send_text(ADMIN, f"{reseller_id} @my_reseller")

    res_info = await svc.get_reseller_info(reseller_id)
    assert res_info["is_reseller"] is True
    assert res_info["balance_mmk"] == 0
    # Reseller receives notification immediately
    assert "Reseller အဖြစ် သတ်မှတ်" in session.last_text(reseller_id)

    # Reseller opens Reseller Panel -> Step 1 (choose type) -> Step 2 (choose duration)
    await tap(reseller_id, "nav:reseller")
    panel_txt = session.last_text(reseller_id)
    assert "2,300 ကျပ်" in panel_txt and "13,800 ကျပ်" in panel_txt and "27,600 ကျပ်" in panel_txt
    await tap(reseller_id, "res:buy")
    assert "Step 1/2" in session.last_text(reseller_id)
    await tap(reseller_id, "res:type:vpn_gb")
    assert "Step 2/2" in session.last_text(reseller_id)

    # Reseller extracts 1m Unlimited (2,300 ks) -> balance goes negative (-2,300)
    await tap(reseller_id, "res:extract:vpn_1m")
    assert await svc.get_balance(reseller_id) == -2_300

    # Reseller extracts 6m 500 GB (6 * 2,300 = 13,800 ks) -> balance goes to -16,100
    await tap(reseller_id, "res:extract:vpn_gb_6m_500")
    assert await svc.get_balance(reseller_id) == -16_100
    assert len(await svc.list_keys(reseller_id)) == 2

    # Reseller views extracted key history with full details & timestamps
    await tap(reseller_id, "res:history:0")
    hist_txt = session.last_text(reseller_id)
    assert "6 လ (500 GB)" in hist_txt and "13,800 ကျပ်" in hist_txt and "ထုတ်ယူချိန်" in hist_txt

    # Admin adds +23,000 ks -> negative balance settles to +6,900 ks
    await tap(ADMIN, f"adm:uact:bal23000:{reseller_id}")
    assert await svc.get_balance(reseller_id) == 6_900


async def test_username_key_generation_search_and_panel_down_alert(svc: Service, tmp_path):
    bot, session, settings, send_text, _, tap = _make_harness(svc, tmp_path)

    # 1. User with username "alice" gets username-based key emails with unique random suffixes
    await send_text(USER, "/start")
    k1 = await svc.grant_plan(ADMIN, USER, "vpn_1m", target_sub_id=0)
    k2 = await svc.grant_plan(ADMIN, USER, "vpn_1m", target_sub_id=0)
    assert k1.email.startswith("alice-") and k2.email.startswith("alice-")
    assert k1.email != k2.email  # unique suffix prevents duplicate emails in 3X-UI

    # 2. Admin can search by key email OR by @username and sees the key emails
    found_by_key = await svc.find_user(k1.email)
    assert found_by_key is not None and found_by_key["user_id"] == USER
    assert len(found_by_key["keys"]) == 2

    await tap(ADMIN, "adm:find")
    await send_text(ADMIN, k2.email)
    card_txt = session.last_text(ADMIN)
    assert k1.email in card_txt and k2.email in card_txt and "alice" in card_txt

    # 3. Panel unreachable triggers admin Telegram alert, and recovery triggers recovery alert
    alert_state: dict[str, int] = {}
    orig_pw = svc.xui._password
    svc.xui._logged_in = False
    svc.xui._password = "broken-password"

    await run_sync_and_notify_once(svc, bot, settings, panel_alert_state=alert_state)
    assert "3X-UI Panel ချိတ်ဆက်၍ မရပါ" in session.last_text(ADMIN)

    # Second run immediately after does NOT spam duplicate alert
    cnt_before = len(session.sent_to(ADMIN))
    await run_sync_and_notify_once(svc, bot, settings, panel_alert_state=alert_state)
    assert len(session.sent_to(ADMIN)) == cnt_before

    # Panel recovers -> admin gets recovery alert
    svc.xui._password = orig_pw
    await run_sync_and_notify_once(svc, bot, settings, panel_alert_state=alert_state)
    assert "ပြန်လည် ချိတ်ဆက်မိပါပြီ" in session.last_text(ADMIN)



