"""ALL customer-facing text (Burmese, Myanmar Unicode — never Zawgyi).

Edit the text freely; keep the {placeholders} intact. Use t("key", name=value).
Consistent emoji palette per spec §9.5: ✨ 🔑 📶 🛡️ 💳 ⏳
"""

from __future__ import annotations

BRAND = "Exabyte Digital Store"
HEADER = "✨ Exabyte Digital Store"
DIVIDER = "━━━━━━━━━━━━━━"

S: dict[str, str] = {
    # --- general ---
    "tagline": "လုံခြုံ မြန်ဆန် စိတ်ချရသော ဒစ်ဂျစ်တယ်ဆိုင်",
    "currency_suffix": "ကျပ်",
    "unlimited": "အကန့်အသတ်မရှိ",
    "days_unit": "{n} ရက်",
    "devices_unit": "စက် {n} လုံး",
    "back": "⬅️ နောက်သို့",
    "cancel": "✖️ ပယ်ဖျက်မည်",
    "unknown_message": "နားမလည်ပါ။ အောက်ပါ မီနူးမှ ရွေးပေးပါ။",
    "rate_limited": "⏳ ခဏစောင့်ပြီးမှ ထပ်နှိပ်ပေးပါ။",
    "banned": "🛡️ သင့်အကောင့်ကို ယာယီ ပိတ်ထားပါသည်။ အကူအညီအတွက် Support ကို ဆက်သွယ်ပါ။",
    "maintenance": "⏳ စနစ်ပြုပြင်နေပါသည်။ ခဏအကြာမှ ပြန်လာပေးပါ။",
    "panel_down": "⏳ ဆာဗာ ခဏ အလုပ်များနေပါသည်။ ခဏစောင့်ပေးပါ၊ ကျွန်ုပ်တို့ အလိုအလျောက် ပြန်ကြိုးစားပေးပါမည်။",
    "generic_error": "တစ်ခုခု မှားယွင်းသွားပါသည်။ ခဏအကြာမှ ထပ်ကြိုးစားပေးပါ။",
    # --- main menu & commands ---
    "welcome_body": (
        '<b>{store}</b> မှ ကြိုဆိုပါတယ်။\n\nOutline VPN ကို 5 GB / 7 ရက် အခမဲ့ စမ်းသုံးပါ။\nသက်တမ်းကို ပထမဆုံး ချိတ်ဆက်သုံးစွဲချိန်မှ စတင်တွက်ပါမည်။\n\nအောက်ပါ မီနူးမှ ရွေးချယ်ပါ။'
    ),
    "exabyte_welcome_body": (
        "⚡ <b>လိုင်းမနှေး၊ လိုင်းမကျရန် အာမခံပေးသည့် - Exabyte VPN Service 💯</b>\n\n"
        '🎁 <b>"အခမဲ့ စမ်းသုံးမည်"</b> ခလုတ်ကို နှိပ်ပြီး အပတ်တိုင်း <b>5GB</b> လက်ဆောင် ယူလို့ရနေပြီနော် 🫡\n\n'
        "✅ <b>မြန်နှုန်းမြင့် Premium Server</b> များကိုသာ သုံးပေးထားပါတယ်။\n"
        "✅ <b>NOC Engineer</b> များက <b>24/7 Shift</b> များဖြင့် Standby ဝန်ဆောင်မှု ပေးသည့် Service ပါ။\n\n"
        '💶 ဝယ်ယူအသုံးပြုလိုပါက <b>"Plan ဝယ်မည်"</b> ခလုတ်ကို နှိပ်ပြီး စောင့်စရာမလိုဘဲ အလွယ်တကူ ဝယ်ယူနိုင်ပါပြီခင်ဗျာ။'
    ),
    "exabyte_btn_open_app": "📳 My Info",
    "exabyte_btn_buy": "💶 Plan ဝယ်မည်",
    "exabyte_btn_support": "💬 Admin နှင့်စကားပြောမည်",
    "exabyte_plan_choose_server": (
        "<b>{plan_name}</b> အတွက် အသုံးပြုလိုသော ဆာဗာကို ရွေးပါ။"
    ),
    "exabyte_order_created": (
        "• <b>Plan:</b> {plan_name} — {days} ရက်\n"
        "• <b>အော်ဒါကုဒ်:</b> <code>{code}</code>\n"
        "• <b>ပေးချေရမည့်ငွေ:</b> <b>{amount}</b>\n\n"
        "💲 <b>ငွေလွှဲရန် အကောင့်များ</b>\n"
        "• <b>KBZPay:</b> <code>{kbz_number}</code> ({kbz_name})\n"
        "• <b>WavePay:</b> <code>{kbz_number}</code> ({kbz_name})\n\n"
        "📌 <b>လုပ်ဆောင်ရန် အဆင့်များ</b>\n"
        "1. Note (မှတ်ချက်) တွင် <code>{code}</code> ဟု <b>မဖြစ်မနေ</b> ထည့်ပေးပါ။\n"
        "2. <b>ငွေလွှဲပြေစာ Screenshot</b> ကို ဤ Chat သို့ တိုက်ရိုက်ပို့ပေးပါ။"
    ),
    "help_body": (
        "🛡️ <b>အသုံးပြုပုံ အကျဉ်းချုပ်</b>\n\n"
        "• <b>အခမဲ့ စမ်းသပ်</b> — အပတ်စဉ် 5 GB (7 ရက်) အခမဲ့ ရယူနိုင်ပါသည်။\n"
        "• <b>Plan ဝယ်မည်</b> — Wave Money / KBZ Pay ဖြင့် ငွေလွှဲပြီး Screenshot ပို့ရုံဖြင့် ဝယ်ယူနိုင်ပါသည်။\n"
        "• <b>ကျွန်ုပ်၏ Key / Data</b> — Key Link၊ လက်ကျန် Data နှင့် သက်တမ်းကို ကြည့်ရှုနိုင်ပါသည်။\n"
        "• <b>ထည့်သွင်းနည်း</b> — ဖုန်းနှင့် ကွန်ပျူတာအတွက် ပုံနှင့်တကွ အဆင့်ဆင့် လမ်းညွှန်။\n\n"
        "Commands: /start • /myid • /help"
    ),
    "myid_body": "🔑 သင့် Telegram ID: <code>{user_id}</code>",
    "btn_open_app": '📱 ဆိုင်ဖွင့်မည်',
    "btn_trial": '🎁 အခမဲ့ စမ်းသုံးမည်',
    "btn_buy": '💶 Plan ဝယ်မည်',
    "btn_my_key": '🔑 ကျွန်ုပ်၏ Key / Data',
    "btn_usage": "📶 သုံးစွဲမှု စစ်မည်",
    "btn_guide": '📖 ချိတ်ဆက်နည်း',
    "btn_support": '💬 Support',
    "btn_home": "🏠 ပင်မမီနူး",
    "btn_regen_key": "🔑 Key အသစ်လဲမည်",
    # --- status ---
    "status_active": "အသုံးပြုနေဆဲ",
    "status_expired": "သက်တမ်းကုန်ပြီ",
    "status_none": "Key မရှိသေးပါ",
    "status_disabled": "ပိတ်ထားသည်",
    "kind_trial": "အခမဲ့ စမ်းသပ်",
    "kind_paid": "ငွေပေး Plan",
    # --- plan badges & cards ---
    "badge_save": "{amount} သက်သာ",
    "badge_best": "အတန်ဆုံး",
    "plan_features": "Data အကန့်အသတ်မရှိ • စက် {devices} လုံး • {days} ရက်",
    "plans_header": (
        "💳 <b>VPN Plan များ ရွေးချယ်ပါ</b>\n\n"
        "♾️ <b>Unlimited Plan</b> <i>(စက် 1 လုံး • ရွေးချယ်ထားသော Server 1 ခု)</i>"
    ),
    "plans_gb_header": (
        "🌐 <b>GB Data Plan</b> <i>(Server Region အားလုံး စိတ်ကြိုက်ပြောင်းသုံးနိုင်သည်)</i>"
    ),
    "plan_card_line": (
        "• <b>{name}</b> ({days} ရက်) — {price_part}{badge_part}"
    ),
    "btn_select_plan": "💳 {name} — {price}",
    "plan_choose_mode": "🔑 <b>{plan_name} — {price}</b> အတွက် ရွေးချယ်ပါ:",
    "btn_buy_new_key": "➕ Key အသစ်ဝယ်မည်",
    "btn_extend_key": "🔄 လက်ရှိ Key တိုးမည် ({email})",
    "plan_choose_server": (
        "🖧 <b>{plan_name}</b> အတွက် အသုံးပြုမည့် Server Region (၁) ခုကို ရွေးပါ\n"
        "<i>(Unlimited Plan သည် နောက်ပိုင်း Server ပြောင်း၍ မရပါ)</i>"
    ),
    "btn_switch_server": "🔄 Server Region ပြောင်းမည်",
    "server_switch_menu": (
        "🖧 <b>Key (<code>{email}</code>) အတွက် Server Region ရွေးချယ်ပါ</b>\n"
        "• လက်ကျန် Data: <b>{remaining}</b>"
    ),
    "server_switched_ok": "✅ <b>{server_name}</b> သို့ ပြောင်းလဲပြီးပါပြီ။ (လက်ကျန် Data: <b>{remaining}</b>)",
    "server_switch_not_allowed": "🔒 Unlimited Plan သည် Server ပြောင်း၍ မရပါ။ GB Data Plan များသာ Server ပြောင်းသုံးနိုင်ပါသည်။",
    # --- trial ---
    "trial_ok": "✅ <b>အပတ်စဉ် အခမဲ့ စမ်းသပ် Key ({gb} GB / {days} ရက်) ရရှိပါပြီ!</b>",
    "trial_too_early": "⏳ အခမဲ့ စမ်းသပ်ကို နောက်ထပ် <b>{remaining}</b> အကြာတွင် ထပ်ယူနိုင်ပါမည်။",
    "trial_paid_active": "🛡️ သင့်တွင် ငွေပေး Plan အသုံးပြုနေဆဲ ဖြစ်သောကြောင့် အခမဲ့ စမ်းသပ် မလိုတော့ပါ။",
    # --- orders / payment ---
    "order_created": (
        "💳 <b>အော်ဒါအသစ် — {plan_name} ({days} ရက်)</b>\n\n"
        "• အော်ဒါကုဒ်: <code>{code}</code>\n"
        "• ပေးချေရမည့်ငွေ: <b>{amount}</b>\n\n"
        "ငွေလွှဲရန် 🔣\n"
        "╰─ wave <code>{kbz_number}</code>  🔸  <b>{kbz_name}</b>\n"
        "╰─ k pay <code>{kbz_number}</code>  🔸  <b>{kbz_name}</b>\n\n"
        "📌 <b>လုပ်ဆောင်ရန် အဆင့်များ</b>\n"
        "1. အထက်ပါ Wave သို့မဟုတ် K Pay (KBZ Pay) နံပါတ်သို့ <b>{amount}</b> အတိအကျ လွှဲပေးပါ။\n"
        "2. မှတ်ချက် (Note) တွင် <code>{code}</code> ဟု ထည့်ပေးပါ။\n"
        "3. ငွေလွှဲပြေစာ <b>Screenshot ပုံကို ဤ Chat သို့ တိုက်ရိုက် ပို့ပေးပါ။</b>"
    ),
    "order_send_photo_prompt": "⏳ ကျေးဇူးပြု၍ အော်ဒါ <code>{code}</code> အတွက် ငွေလွှဲ Screenshot ပုံ (Photo) ကို ပို့ပေးပါ။",
    "order_received_wait": (
        "⏳ <b>Screenshot လက်ခံရရှိပါပြီ။</b>\n"
        "အော်ဒါကုဒ်: <code>{code}</code>\n"
        "စစ်ဆေးပြီးသည်နှင့် သင့် Key ကို အလိုအလျောက် ပို့ပေးပါမည်။"
    ),
    "order_instant_key_intro": (
        "✨ <b>အော်ဒါ <code>{code}</code> ({plan_name}) လက်ခံရရှိပါပြီ။</b>"
    ),
    "order_key_extended": (
        "✨ <b>အော်ဒါ <code>{code}</code> ({plan_name}) လက်ခံရရှိပါပြီ။</b>\n"
        "• လက်ရှိ Key တွင် <b>+{days} ရက်</b> နှင့် <b>{data_label}</b> တိုးပေးထားပါသည်။\n"
        "• သက်တမ်းကုန်ရက်: <b>{expiry_date}</b> (<b>{days_left} ရက်</b> ကျန်)\n"
        "• Key အသစ် ထပ်ထည့်ရန် မလိုဘဲ လက်ရှိ Key အတိုင်း ဆက်သုံးနိုင်ပါသည်။"
    ),
    "order_cancelled": "အော်ဒါ <code>{code}</code> ကို ပယ်ဖျက်ပြီးပါပြီ။",
    "order_open_exists": "⏳ သင့်တွင် မပြီးသေးသော အော်ဒါ <code>{code}</code> ရှိနေပါသည်။ ၎င်းကို အရင် ပြီးအောင် လုပ်ပေးပါ (သို့) ပယ်ဖျက်ပါ။",
    "order_not_found": "အော်ဒါ ရှာမတွေ့ပါ။",
    "order_bad_state": "ဤအော်ဒါကို ယခု ပြင်ဆင်၍ မရတော့ပါ။",
    "order_duplicate_screenshot": "💳 ဤ Screenshot ကို အခြားအော်ဒါတွင် အသုံးပြုပြီးသား ဖြစ်ပါသည်။ ငွေလွှဲပြေစာ အသစ်ကို ပို့ပေးပါ။",
    "insufficient_balance": "💰 လက်ကျန်ငွေ မလုံလောက်ပါ။ လိုအပ်ငွေ: <b>{required}</b> • လက်ရှိ လက်ကျန်ငွေ: <b>{balance}</b>",
    "reseller_not_allowed": "💼 ဤလုပ်ဆောင်ချက်ကို Reseller အကောင့်များသာ အသုံးပြုနိုင်ပါသည်။",
    "reseller_wallet_banner": "\n💼 <b>Reseller အကောင့် (1 လ = 2,300 ကျပ်)</b>\n💰 လက်ကျန်ငွေ: <b>{balance}</b>",
    "reseller_paid_intro": (
        "✅ <b>အော်ဒါ <code>{code}</code> ({plan_name}) ကို Reseller Balance မှ နှုတ်ယူ၍ Key ထုတ်ပေးပြီးပါပြီ!</b>\n"
        "• ကျသင့်ငွေ: <b>{amount}</b>\n"
        "• လက်ရှိ လက်ကျန်ငွေ: <b>{balance}</b>"
    ),
    "btn_pay_with_balance": "⚡ Balance ဖြင့် ချက်ချင်းထုတ်မည် (-{amount})",
    "btn_reseller_panel": "💼 Reseller Panel",
    "order_expired": "⏳ အော်ဒါ <code>{code}</code> သည် 24 နာရီ ကျော်သွားသောကြောင့် ပယ်ဖျက်လိုက်ပါပြီ။ လိုအပ်ပါက အသစ်ပြန်မှာပါ။",
    "order_approved": "✨ ငွေပေးချေမှု အတည်ပြုပြီးပါပြီ။ ကျေးဇူးတင်ပါသည်။",
    "order_approved_card": (
        "<b>✨ ငွေပေးချေမှု အတည်ပြုပြီးပါပြီ။ ကျေးဇူးတင်ပါသည်။</b>\n"
        "• Plan: <b>{plan_name}</b> (+{days} ရက် • {data_label})\n"
        "• သက်တမ်းကုန်ရက်: <b>{expiry_date}</b> (<b>{days_left} ရက်</b> ကျန်)\n"
        "• Key အသစ် ထပ်ထည့်ရန် မလိုဘဲ လက်ရှိ Key အတိုင်း ဆက်သုံးနိုင်ပါသည်။"
    ),
    "order_rejected": "❌ ငွေပေးချေမှုကို အတည်မပြုနိုင်ပါ။",
    "order_rejected_reason": "❌ ငွေပေးချေမှုကို အတည်မပြုနိုင်ပါ။\nအကြောင်းရင်း: <b>{reason}</b>",
    # --- key & usage ---
    "key_card": (
        "🔑 <b>သင့် VPN Key နှင့် Data အချက်အလက်</b>\n\n"
        "• <b>အမျိုးအစား</b> — <b>{kind}</b> ({status})\n"
        "{usage_line}\n"
        "• <b>သက်တမ်းကုန်ရက်</b> — <b>{expiry_date}</b> (<b>{days_left} ရက်</b> ကျန်)\n\n"
        "📋 <b>Key Link (တစ်ချက်နှိပ်၍ Copy ကူးပါ):</b>\n"
        "<code>{link}</code>"
    ),
    "usage_card_trial": (
        "📶 <b>Data သုံးစွဲမှု (အခမဲ့ စမ်းသပ်)</b>\n"
        "{bar} <b>{percent}%</b>\n"
        "• သုံးပြီး: <b>{used}</b> / <b>{quota}</b>\n"
        "• လက်ကျန် သက်တမ်း: <b>{days_left} ရက်</b> ({expiry_date})\n"
        "• အခြေအနေ: <b>{status}</b>"
    ),
    "usage_card_paid_gb": (
        "📶 <b>Data သုံးစွဲမှု (GB Plan — Server Region အားလုံး ပြောင်းသုံးနိုင်သည်)</b>\n"
        "{bar} <b>{percent}%</b>\n"
        "• သုံးပြီး: <b>{used}</b> / <b>{quota}</b> (လက်ကျန်: <b>{remaining}</b>)\n"
        "• လက်ကျန် သက်တမ်း: <b>{days_left} ရက်</b> ({expiry_date})\n"
        "• အခြေအနေ: <b>{status}</b>"
    ),
    "usage_card_paid": (
        "📶 <b>Data သုံးစွဲမှု (Unlimited Plan)</b>\n"
        "• Data ပမာဏ: <b>အကန့်အသတ်မရှိ (Unlimited)</b>\n"
        "• လက်ရှိ သုံးပြီး: <b>{used}</b>\n"
        "• လက်ကျန် သက်တမ်း: <b>{days_left} ရက်</b> ({expiry_date})\n"
        "• အခြေအနေ: <b>{status}</b>"
    ),
    "regen_too_early": "⏳ Key အသစ်ကို 24 နာရီ တစ်ကြိမ်သာ ပြောင်းနိုင်ပါသည်။ <b>{remaining}</b> အကြာမှ ထပ်ကြိုးစားပါ။",
    "regen_not_allowed": "🔑 Key ပြောင်းခြင်းကို ငွေပေး Plan အသုံးပြုသူများသာ လုပ်နိုင်ပါသည်။",
    "regen_ok": "🔑 Key အသစ် ထုတ်ပေးပြီးပါပြီ။ App ထဲတွင် Key အဟောင်းကို ဖျက်ပြီး အသစ်ကို ထည့်ပါ။",
    "no_key": "🔑 သင့်တွင် Key မရှိသေးပါ။ အခမဲ့ စမ်းသပ် (သို့) Plan ဝယ်ယူပါ။",
    # --- setup guides ---
    "guide_menu": (
        "🛡️ <b>VPN ထည့်သွင်းနည်း လမ်းညွှန်</b>\n\n"
        "သင်အသုံးပြုသော စက်အမျိုးအစားကို ရွေးချယ်ပါ။"
    ),
    "btn_guide_android": "📱 Android",
    "btn_guide_ios": "🍎 iPhone / iPad (iOS)",
    "btn_guide_desktop": "💻 Windows / Mac",
    "guide_install_android": "Play Store တွင် <b>Outline</b> ဟုရှာ၍ Install လုပ်ပါ။",
    "guide_install_ios": "App Store တွင် <b>Outline</b> ဟုရှာ၍ Install လုပ်ပါ။",
    "guide_install_desktop": "<b>getoutline.org</b> မှ <b>Outline Client</b> ကို Download ဆွဲ၍ Install လုပ်ပါ။",
    "guide_step1": (
        "1️⃣ <b>Key ကို Copy ကူးပါ</b>\n"
        "Bot ပို့ပေးထားသော <code>ss://...</code> Key Link ကို တစ်ချက်နှိပ်ပါ။\n"
        "<i>Copied to clipboard</i> ပေါ်လာလျှင် ကူးပြီးပါပြီ။\n"
        "(Key ကြည့်ရန် 🔑 ကျွန်ုပ်၏ Key / Data ကို နှိပ်ပါ)"
    ),
    "guide_step2": (
        "2️⃣ <b>Outline App ဖွင့်ပြီး ＋ နှိပ်ပါ</b>\n"
        "{install}\n"
        "App ညာဘက် အပေါ်ထောင့်ရှိ <b>＋</b> ကို နှိပ်ပါ။"
    ),
    "guide_step3": (
        "3️⃣ <b>ADD SERVER နှိပ်ပါ</b>\n"
        "Outline က ကူးထားသော Key ကို အလိုအလျောက် ဖတ်ပေးပါမည်။\n"
        "မပေါ်လာပါက အကွက်ထဲသို့ Key ကို Paste လုပ်ပြီး <b>ADD SERVER</b> နှိပ်ပါ။"
    ),
    "guide_step4": (
        "4️⃣ <b>CONNECT နှိပ်ပါ</b>\n"
        "VPN ခွင့်ပြုချက် တောင်းလာလျှင် <b>OK / Allow</b> နှိပ်ပါ။\n"
        "<b>Connected</b> ပေါ်လာလျှင် အသုံးပြုနိုင်ပါပြီ ✅"
    ),
    "guide_done": (
        "✅ <b>{platform} — ထည့်သွင်းပြီးပါပြီ!</b>\n"
        "အပေါ်က ပုံ (၄) ပုံအတိုင်း လုပ်ဆောင်ပါ။ အခက်အခဲရှိပါက 💬 Support ကို ဆက်သွယ်ပါ။"
    ),
    "guide_android": (
        "📱 <b>Android အတွက် ထည့်သွင်းနည်း</b>\n\n"
        "အကြံပြု App များ: <b>Outline</b>, <b>Hiddify</b>, <b>v2rayNG</b>, <b>Shadowsocks</b>\n\n"
        "1. Play Store မှ <b>Outline</b> (သို့) <b>v2rayNG</b> ကို ဒေါင်းလုဒ်ဆွဲပါ။\n"
        "2. Bot မှ <code>ss://...</code> Key Link ကို တစ်ချက်နှိပ်၍ Copy ကူးပါ။\n"
        "3. App ကိုဖွင့်ပြီး <b>'+' (Add Server)</b> ကိုနှိပ်ပါ — Clipboard မှ အလိုအလျောက် ဖတ်ပေးပါမည် (သို့) QR Code ကို Scan ဖတ်ပါ။\n"
        "4. <b>Connect</b> ကိုနှိပ်၍ အသုံးပြုနိုင်ပါပြီ။"
    ),
    "guide_ios": (
        "🍎 <b>iPhone / iPad (iOS) အတွက် ထည့်သွင်းနည်း</b>\n\n"
        "အကြံပြု App များ: <b>Outline</b>, <b>Streisand</b>, <b>Hiddify</b>\n\n"
        "1. App Store မှ <b>Outline</b> (သို့) <b>Streisand</b> ကို ထည့်သွင်းပါ။\n"
        "2. Bot မှ <code>ss://...</code> Key Link ကို Copy ကူးပါ။\n"
        "3. App ကိုဖွင့်ပြီး <b>'+'</b> နှိပ်၍ <b>Import from Clipboard</b> (သို့) <b>Scan QR</b> ကို ရွေးပါ။\n"
        "4. VPN Permission ကို <b>Allow</b> ပေးပြီး Connect လုပ်ပါ။"
    ),
    "guide_desktop": (
        "💻 <b>Windows / macOS အတွက် ထည့်သွင်းနည်း</b>\n\n"
        "အကြံပြု App များ: <b>Outline Client</b>, <b>Hiddify</b>\n\n"
        "1. <b>Outline Client</b> (သို့) <b>Hiddify</b> ကို ကွန်ပျူတာတွင် ထည့်သွင်းပါ။\n"
        "2. <code>ss://...</code> Key Link ကို Copy ကူးပါ။\n"
        "3. App ထဲတွင် <b>Add Server / '+'</b> ကိုနှိပ်ပြီး Key ကို Paste ထည့်ပါ။\n"
        "4. <b>Connect</b> နှိပ်၍ အသုံးပြုပါ။"
    ),
    # --- support ---
    "support_body": (
        "💬 <b>အကူအညီ လိုအပ်ပါသလား?</b>\n\n"
        "ငွေပေးချေမှု သို့မဟုတ် Key အသုံးပြုရာတွင် အခက်အခဲရှိပါက အောက်ပါခလုတ်မှတစ်ဆင့် Admin ထံ ဆက်သွယ်နိုင်ပါသည်။"
    ),
    "btn_contact_support": "💬 Support သို့ စာပို့ရန်",
    # --- automated notifications ---
    "notify_expiring_1d": (
        "⏳ <b>သက်တမ်းကုန်ဆုံးရန် 1 ရက်သာ လိုပါတော့သည်။</b>\n"
        "သင့် VPN Key သည် <b>{expiry_date}</b> တွင် သက်တမ်းကုန်ပါမည်။ အဆက်မပြတ် သုံးနိုင်ရန် Plan သက်တမ်းတိုးထားနိုင်ပါသည်။"
    ),
    "notify_expired": (
        "⏳ <b>သင့် VPN Key သက်တမ်းကုန်သွားပါပြီ။</b>\n"
        "ဆက်လက်အသုံးပြုလိုပါက Plan ဝယ်ယူ၍ ချက်ချင်း သက်တမ်းတိုးနိုင်ပါသည်။"
    ),
    "notify_quota_80": (
        "📶 <b>အခမဲ့ စမ်းသပ် Data 80% ပြည့်ပါပြီ။</b>\n"
        "သုံးပြီး: <b>{used}</b> / <b>{quota}</b>။ Data အကန့်အသတ်မရှိ သုံးလိုပါက ငွေပေး Plan သို့ အဆင့်မြှင့်နိုင်ပါသည်။"
    ),
    "notify_quota_100": (
        "📶 <b>အခမဲ့ စမ်းသပ် Data ကုန်သွားပါပြီ။</b>\n"
        "Data အကန့်အသတ်မရှိ ဆက်သုံးလိုပါက ငွေပေး Plan ဝယ်ယူနိုင်ပါသည်။"
    ),
    # --- admin (kept concise; admin also sees Burmese UI) ---
    "admin_menu": "🛡️ <b>Admin Panel</b>\nလုပ်ဆောင်လိုသည်ကို ရွေးပါ။",
    "btn_adm_pending": "💳 စစ်ဆေးရန် အော်ဒါများ ({n})",
    "btn_adm_stats": "📶 စာရင်းချုပ် (Stats)",
    "btn_adm_find": "🔑 သုံးစွဲသူ ရှာရန်",
    "btn_adm_broadcast": "✨ အားလုံးထံ စာပို့ရန်",
    "btn_adm_maint": "⏳ ပြုပြင်မှုစနစ်: {state}",
    "btn_adm_csv": "📋 အော်ဒါ CSV ထုတ်ရန်",
    "btn_approve": "✅ Paid (အတည်ပြုမည်)",
    "btn_reject": "❌ Unpaid (ငွေမရရှိပါ)",
    "btn_suspend_key": "⏸️ Key ယာယီပိတ်မည်",
    "btn_resume_key": "▶️ Key ပြန်ဖွင့်မည်",
    "btn_edit_key": "✏️ Key ပြင်မည်",
    "btn_msg_user": "✉️ စာပို့မည်",
    "btn_adm_web": "🌐 Web Admin ဖွင့်မည်",
    "btn_adm_panels": "🖧 3X-UI ဆာဗာများ ({n})",
    "btn_skip_reason": "အကြောင်းရင်း မထည့်ဘဲ ပယ်ချမည်",
    "adm_new_order_caption": (
        "💳 <b>ငွေလွှဲ Screenshot နှင့် Key အချက်အလက်</b>\n"
        "• အော်ဒါ: <code>{code}</code>\n"
        "• အကောင့် ID: <code>{user_id}</code> ({username})\n"
        "• Package: <b>{plan_name}</b> ({days} ရက်) — <b>{amount}</b>\n"
        "• Key: <code>{key_email}</code> ({key_status})\n"
        "• အခြေအနေ: <b>Key ကြိုတင်ထုတ်ပေးပြီး (စစ်ဆေးရန်)</b>"
    ),
    "adm_ask_reject_reason": "အော်ဒါ <code>{code}</code> ပယ်ချရသည့် အကြောင်းရင်းကို စာရိုက်ပို့ပါ (သို့) အောက်ပါခလုတ်ကို နှိပ်ပါ။",
    "adm_ask_msg_user": "သုံးစွဲသူ <code>{user_id}</code> ထံ ပို့လိုသော စာသားကို ရိုက်ပို့ပါ။",
    "adm_msg_from_admin": "🛡️ <b>Admin မှ အကြောင်းကြားစာ</b>\n\n{text}",
    "key_suspended_notify": "⏸️ သင့် VPN Key ကို Admin မှ ယာယီ ပိတ်ထားပါသည်။ အကူအညီလိုပါက Support သို့ ဆက်သွယ်ပါ။",
    "key_resumed_notify": "▶️ သင့် VPN Key ကို ပြန်လည် ဖွင့်ပေးလိုက်ပါပြီ။",
    "sub_link_section": "\n🌐 <b>All-in-One Subscription Link:</b>\n<code>{sub_url}</code>\n",
    "extra_servers_section": "\n🖧 <b>အပို ဆာဗာ Key များ:</b>\n{servers}",
    "adm_stats_body": (
        "📶 <b>Exabyte စာရင်းချုပ်</b>\n\n"
        "• စုစုပေါင်း သုံးစွဲသူ: <b>{total_users}</b>\n"
        "• ငွေပေး Plan (Active): <b>{active_paid}</b>\n"
        "• အခမဲ့ စမ်းသပ် (Active): <b>{active_trials}</b>\n"
        "• စစ်ဆေးရန် အော်ဒါ: <b>{pending_orders}</b>\n"
        "• ယနေ့ ဝင်ငွေ: <b>{today_revenue}</b>\n"
        "• ယခုလ ဝင်ငွေ: <b>{month_revenue}</b>"
    ),
    "adm_ask_find": "ရှာလိုသော Telegram ID၊ @username (သို့) Key Email ကို ပို့ပေးပါ။",
    "adm_user_not_found": "သုံးစွဲသူ ရှာမတွေ့ပါ။",
    "adm_user_card": (
        "🔑 <b>သုံးစွဲသူ အချက်အလက်</b>\n"
        "• ID: <code>{user_id}</code> ({username})\n"
        "• Banned: <b>{banned}</b>\n"
        "• Key: <b>{key_summary}</b>\n"
        "• အော်ဒါအရေအတွက်: <b>{order_count}</b>"
    ),
    "adm_ask_broadcast": "သုံးစွဲသူ အားလုံးထံ ပို့လိုသော စာသားကို ရိုက်ပို့ပါ။",
    "adm_broadcast_preview": "✨ <b>ပို့မည့်စာ နမူနာ</b> ({count} ဦးထံ ပို့ပါမည်)\n\n{text}",
    "btn_adm_broadcast_confirm": "✅ အတည်ပြု ပို့မည်",
    "adm_broadcast_done": "✨ စာပို့ပြီးပါပြီ — အောင်မြင်: <b>{ok}</b>၊ မရောက်: <b>{failed}</b>",
    "adm_action_done": "✅ လုပ်ဆောင်ပြီးပါပြီ။",
    "adm_no_pending": "စစ်ဆေးရန် အော်ဒါ မရှိပါ။",
}

S.update({'guide_simple': '<b>Outline ချိတ်ဆက်နည်း</b>\n\n<b>1.</b> အောက်ပါ ခလုတ်မှ Outline ကို ဒေါင်းလုဒ်လုပ်ပြီး ထည့်သွင်းပါ။\n<b>2.</b> မိမိ Key ကို Copy လုပ်ပါ။ Outline ဖွင့်ပြီး <b>＋</b> နှိပ်ပါ။ Key ကို Paste လုပ်ပြီး <b>Confirm / Add server</b> နှိပ်ပါ။\n<b>3.</b> <b>Connect</b> နှိပ်ပါ။ VPN ခွင့်ပြုချက်တောင်းလျှင် <b>Allow / OK</b> နှိပ်ပါ။\n\n<b>Connected</b> ဖြစ်လျှင် အသုံးပြုနိုင်ပါပြီ။', 'join_required': 'အခမဲ့ VPN စမ်းသုံးရန် Outline Plus MM ချန်နယ်သို့ အရင် ဝင်ရောက်ပေးပါ။ ပြီးလျှင် “ဝင်ပြီးပါပြီ” ကို နှိပ်ပါ။', 'btn_join': '📢 ချန်နယ်သို့ ဝင်မည်', 'btn_check_join': '✅ ဝင်ပြီးပါပြီ', 'join_ok': 'ဝင်ရောက်ထားကြောင်း အတည်ပြုပြီးပါပြီ။', 'apk_caption': 'Outline Android APK • တရားဝင် Outline download မှ ရယူထားသော မိတ္တူဖြစ်ပါသည်။ နောက်ဗားရှင်းများကို မိမိဘာသာ အပ်ဒိတ်လုပ်ရန် လိုအပ်ပါသည်။'})


def t(key: str, **kwargs: object) -> str:
    """Look up a string; missing keys raise loudly in tests rather than showing English."""
    text = S[key]
    return text.format(**kwargs) if kwargs else text
