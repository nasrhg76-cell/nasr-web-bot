from pathlib import Path
p = Path("run_bot_and_web.py")
s = p.read_text(encoding="utf-8")
anchor = '    text = msg["text"].strip()\n'
hook = (
    '    if text.lower().startswith(("/dns", "/whois", "/lookup")):\n'
    '        _tok = TELEGRAM_API.rsplit("/bot", 1)[-1]\n'
    '        if await asyncio.to_thread(handle_dns_whois_tg_command, text, msg["chat"]["id"], _tok):\n'
    '            return\n'
)
if "handle_dns_whois_tg_command, text" in s:
    print("ALREADY")
elif s.count(anchor) == 1:
    p.write_text(s.replace(anchor, anchor + hook), encoding="utf-8")
    print("HOOK_ADDED")
else:
    print("ANCHOR_COUNT", s.count(anchor))
