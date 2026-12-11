from pathlib import Path
p = Path("run_bot_and_web.py"); s = p.read_text(encoding="utf-8")
if "_net_callback" in s:
    raise SystemExit("ALREADY_PATCHED")

a = '                {"text": "🔄 تحديث القائمة", "callback_data": "btn_refresh"},\n            ],\n'
assert s.count(a) == 1
s = s.replace(a, a + '            [{"text": "🌐 أدوات الشبكة", "callback_data": "btn_net"}],\n')

b = 'elif text.split(" ")[0] in ("/ip", "/mac", "/domain"):'
assert s.count(b) == 1
s = s.replace(b, 'elif text.split(" ")[0] in ("/ip", "/mac", "/domain", "/net"):')
c = '"/domain": bot_lookups.domain_info}[cmd]'
assert s.count(c) == 1
s = s.replace(c, '"/domain": bot_lookups.domain_info, "/net": bot_lookups.net_all}[cmd]')

d = "async def handle_callback_query_legacy(cq: dict):"
assert s.count(d) == 1
new = r'''NET_TEXTS = {
    "net_ip": "🛰 فحص IP\n━━━━━━━━━━\nيعرض: الجهة المالكة للعنوان، نوع التخصيص، ونطاق العناوين (البداية والنهاية).\nالاستخدام:\n/ip 8.8.8.8",
    "net_mac": "🔌 شركة MAC\n━━━━━━━━━━\nيعرض: الشركة المصنّعة لبطاقة الشبكة من عنوان MAC.\nالاستخدام:\n/mac 44:38:39:ff:ef:57",
    "net_domain": "🌍 معلومات نطاق\n━━━━━━━━━━\nيعرض: حالة النطاق، تاريخ التسجيل، تاريخ الانتهاء، وخوادم الأسماء.\nالاستخدام:\n/domain example.com",
    "net_all": "🔎 بحث شامل\n━━━━━━━━━━\nيتعرف على نوع المُدخل تلقائياً:\n• IP: معلومات العنوان\n• MAC: الشركة المصنّعة\n• نطاق: معلوماته + عناوين IP التي يشير إليها + معلومات أول عنوان\nالاستخدام:\n/net example.com",
}

async def _net_callback(cq, data):
    import asyncio, requests
    chat_id = ((cq.get("message") or {}).get("chat") or {}).get("id")
    def _post(method, payload):
        return requests.post(f"{TELEGRAM_API}/{method}", json=payload, timeout=15)
    await asyncio.to_thread(_post, "answerCallbackQuery", {"callback_query_id": cq.get("id")})
    if not chat_id:
        return
    if data == "btn_net":
        text = ("🌐 أدوات الشبكة\n━━━━━━━━━━\n"
                "🛰 فحص IP: الجهة المالكة ونطاق العناوين\n"
                "🔌 شركة MAC: الشركة المصنّعة للجهاز\n"
                "🌍 معلومات نطاق: التسجيل والانتهاء وخوادم الأسماء\n"
                "🔎 بحث شامل: يجمع الكل تلقائياً حسب نوع المُدخل")
        kb = {"inline_keyboard": [
            [{"text": "🛰 فحص IP", "callback_data": "net_ip"}, {"text": "🔌 شركة MAC", "callback_data": "net_mac"}],
            [{"text": "🌍 معلومات نطاق", "callback_data": "net_domain"}],
            [{"text": "🔎 بحث شامل", "callback_data": "net_all"}],
            [{"text": "⬅️ رجوع للقائمة", "callback_data": "btn_refresh"}],
        ]}
    else:
        text = NET_TEXTS.get(data, "خيار غير معروف.")
        kb = {"inline_keyboard": [[{"text": "⬅️ أدوات الشبكة", "callback_data": "btn_net"}]]}
    await asyncio.to_thread(_post, "sendMessage", {"chat_id": chat_id, "text": text, "reply_markup": kb})


async def handle_callback_query_legacy(cq: dict):
    data = cq.get("data", "") or ""
    if data == "btn_net" or data.startswith("net_"):
        await _net_callback(cq, data)
        return
    await _legacy_orig(cq)


async def _legacy_orig(cq: dict):'''
s = s.replace(d, new)
p.write_text(s, encoding="utf-8"); print("PATCHED")
