import re
from pathlib import Path
p = Path("run_bot_and_web.py"); s = p.read_text(encoding="utf-8")
if "WELCOME_TXT" in s:
    raise SystemExit("ALREADY_PATCHED")

h = "async def handle_message(msg: dict):"
assert s.count(h) == 1
consts = r'''PENDING_NET = {}

WELCOME_TXT = """🛡️━━━━━━━━━━━━━━━━🛡️
      نصر الرويشان | NASR CYBER
🛡️━━━━━━━━━━━━━━━━🛡️

🔐 مرحباً بكم في بوت نصر الرويشان
بوابتكم للاستطلاع الأمني وفحص البنية الرقمية بدقة وعمق.

⚡ ما يقدمه البوت:
🛰 فحص IP — الجهة المالكة ونطاق العناوين
🔌 MAC — الشركة المصنّعة للجهاز
🌍 النطاقات — التسجيل والانتهاء وخوادم الأسماء
🔎 شامل — تقرير موحّد بضغطة واحدة
🐶 ReconDog — أدوات استطلاع متقدمة
📥 سحب الصفحات — حفظ ملفات موقع للتحليل

🔒 للاستخدام المصرّح به فقط.
اختر من الأزرار 👇"""

HUB_TXT = """👑 نصر الرويشان — مركز الخدمات
━━━━━━━━━━━━━━━━
كل خدمات البوت في مكان واحد. اضغط الخدمة ثم أرسل القيمة:

🛰 فحص IP  |  🔌 شركة MAC  |  🌍 معلومات نطاق
🔎 شامل ببصمة نصر الرويشان: يتعرف على المُدخل تلقائياً
🐶 ReconDog  |  📥 سحب صفحة"""

HUB_KB = {"inline_keyboard": [
    [{"text": "🛰 فحص IP", "callback_data": "net_ip"}, {"text": "🔌 شركة MAC", "callback_data": "net_mac"}],
    [{"text": "🌍 معلومات نطاق", "callback_data": "net_domain"}, {"text": "🔎 شامل ببصمة نصر الرويشان", "callback_data": "net_all"}],
    [{"text": "🐶 ReconDog", "callback_data": "btn_dog"}, {"text": "📥 سحب صفحة", "callback_data": "btn_grab"}],
    [{"text": "⬅️ القائمة الرئيسية", "callback_data": "btn_refresh"}],
]}


'''
s = s.replace(h, consts + h)

w = "await send_msg(chat_id, welcome_txt, reply_markup=build_main_menu_keyboard())"
assert s.count(w) == 1
s = s.replace(w, "await send_msg(chat_id, WELCOME_TXT, reply_markup=build_main_menu_keyboard())")

pat = re.compile(r"def build_main_menu_keyboard\(\) -> dict:.*?(?=\n\nasync def direct_grab_to_bot)", re.S)
assert len(pat.findall(s)) == 1
kb = '''def build_main_menu_keyboard() -> dict:
    """القائمة الرئيسية."""
    return {
        "inline_keyboard": [
            [
                {"text": "🌐 أدوات الشبكة", "callback_data": "btn_net"},
                {"text": "🐶 ReconDog", "callback_data": "btn_dog"},
            ],
            [
                {"text": "📥 سحب صفحة", "callback_data": "btn_grab"},
                {"text": "🔄 تحديث", "callback_data": "btn_refresh"},
            ],
            [{"text": "👑 نصر الرويشان", "callback_data": "btn_nasr"}],
        ]
    }'''
s = pat.sub(lambda m: kb, s, count=1)

c1 = 'if data == "btn_net" or data.startswith("net_"):'
assert s.count(c1) == 1
s = s.replace(c1, 'if data in ("btn_net", "btn_nasr", "btn_refresh") or data.startswith("net_"):')

c2 = '    if data == "btn_net":\n'
assert s.count(c2) == 1
s = s.replace(c2, '''    if data == "btn_refresh":
        text = WELCOME_TXT
        kb = build_main_menu_keyboard()
    elif data == "btn_nasr":
        text = HUB_TXT
        kb = HUB_KB
    elif data == "btn_net":
''')

c3 = '        text = NET_TEXTS.get(data, "خيار غير معروف.")\n'
assert s.count(c3) == 1
s = s.replace(c3, c3 + '''        if data in NET_TEXTS:
            PENDING_NET[chat_id] = data
            text += "\\n\\n✍️ أرسل الآن القيمة في رسالة عادية."
''')

c4 = '    elif text.split(" ")[0] in ("/ip", "/mac", "/domain", "/net"):\n'
assert s.count(c4) == 1
s = s.replace(c4, '''    elif text and not text.startswith("/") and PENDING_NET.get(chat_id):
        import bot_lookups
        kind = PENDING_NET.pop(chat_id)
        fn = {"net_ip": bot_lookups.ip_info, "net_mac": bot_lookups.mac_info, "net_domain": bot_lookups.domain_info, "net_all": bot_lookups.net_all}[kind]
        out = await asyncio.to_thread(fn, text.strip())
        await send_msg(chat_id, out, reply_markup={"inline_keyboard": [[{"text": "⬅️ أدوات الشبكة", "callback_data": "btn_net"}]]})
''' + c4)

p.write_text(s, encoding="utf-8"); print("PATCHED")
