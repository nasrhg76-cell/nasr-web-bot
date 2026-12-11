from pathlib import Path
p = Path("run_bot_and_web.py"); s = p.read_text(encoding="utf-8")
if "from domain_recon import run as _dr" in s:
    raise SystemExit("ALREADY_PATCHED")
marker = '    if tool_name.lower() in ("recondog", "dog"):\n'
assert s.count(marker) == 1
patch = marker + '''        if target and "." in target:
            try:
                from domain_recon import run as _dr
                d = target.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
                r = _dr(d)
                rd = r.get("rdap", {})
                ln = ["🌐 " + d]
                if r.get("rdap_error"):
                    ln.append("RDAP: " + r["rdap_error"])
                else:
                    ln.append("الحالة: " + ", ".join(rd.get("status") or []))
                    ln.append("التسجيل: " + str(rd.get("registration")))
                    ln.append("الانتهاء: " + str(rd.get("expiration")))
                    ln.append("خوادم الأسماء: " + ", ".join(rd.get("nameservers") or []))
                ips = r.get("dns", {}).get("ips")
                if ips:
                    ln.append("العناوين: " + ", ".join(ips))
                return "\\n".join(ln)
            except Exception as exc:
                return f"تعذر فحص النطاق: {exc}"
'''
p.write_text(s.replace(marker, patch), encoding="utf-8"); print("PATCHED")
