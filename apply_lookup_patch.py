from pathlib import Path
p = Path("run_bot_and_web.py"); s = p.read_text(encoding="utf-8")
if "bot_lookups" in s:
    raise SystemExit("ALREADY_PATCHED")
marker = '    elif text.startswith("/acc "):\n'
assert s.count(marker) == 1
patch = '''    elif text.startswith(("/ip ", "/mac ", "/domain ")):
        import html, bot_lookups
        cmd, _, arg = text.partition(" ")
        fn = {"/ip": bot_lookups.ip_info, "/mac": bot_lookups.mac_info, "/domain": bot_lookups.domain_info}[cmd]
        out = await asyncio.to_thread(fn, arg.strip())
        await send_msg(chat_id, "<pre>" + html.escape(out) + "</pre>", parse_mode="HTML")
'''
p.write_text(s.replace(marker, patch + marker), encoding="utf-8"); print("PATCHED")
