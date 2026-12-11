import re
from pathlib import Path
p = Path("run_bot_and_web.py"); s = p.read_text(encoding="utf-8")
if "bot_extras" in s:
    raise SystemExit("ALREADY_PATCHED")

pat = re.compile(r'        fn = \{"net_ip".*?\n        out = await asyncio\.to_thread\(fn, text\.strip\(\)\)\n', re.S)
assert len(pat.findall(s)) == 1
s = pat.sub(lambda m: "        import bot_extras\n        out = await asyncio.to_thread(bot_extras.run_tool, kind, chat_id, text.strip())\n", s, count=1)

a = '            [{"text": "👑 نصر الرويشان", "callback_data": "btn_nasr"}],\n'
assert s.count(a) == 1
s = s.replace(a, '            [{"text": "🛡️ أدوات الحماية", "callback_data": "net_menu_sec"}, {"text": "📞 أدوات الأرقام", "callback_data": "net_menu_num"}],\n' + a)

b = '    [{"text": "⬅️ القائمة الرئيسية", "callback_data": "btn_refresh"}],\n]}'
assert s.count(b) == 1
s = s.replace(b, '    [{"text": "🛡️ أدوات الحماية", "callback_data": "net_menu_sec"}, {"text": "📞 أدوات الأرقام", "callback_data": "net_menu_num"}],\n' + b)

c = '    if data == "btn_refresh":\n        text = WELCOME_TXT\n'
assert s.count(c) == 1
s = s.replace(c, '    import bot_extras\n    if data in bot_extras.MENUS:\n        text, kb = bot_extras.MENUS[data]\n    elif data == "btn_refresh":\n        text = WELCOME_TXT\n')

d = '        text = NET_TEXTS.get(data, "خيار غير معروف.")\n        if data in NET_TEXTS:\n'
assert s.count(d) == 1
s = s.replace(d, '        text = {**NET_TEXTS, **bot_extras.EXTRA_TEXTS}.get(data, "خيار غير معروف.")\n        if data in NET_TEXTS or data in bot_extras.EXTRA_TEXTS:\n')

p.write_text(s, encoding="utf-8"); print("PATCHED")
