import html
from domain_recon import run

def domain_report(domain: str) -> str:
    domain = domain.strip().lower().replace("http://", "").replace("https://", "").split("/")[0]
    if not domain or "." not in domain:
        return "اكتب نطاقاً صحيحاً، مثال: /domain example.com"
    r = run(domain)
    rd = r.get("rdap", {})
    lines = [f"🌐 <b>{html.escape(domain)}</b>"]
    if r.get("rdap_error"):
        lines.append("RDAP: " + html.escape(r["rdap_error"]))
    else:
        lines.append("الحالة: " + html.escape(", ".join(rd.get("status") or [])))
        lines.append("التسجيل: " + str(rd.get("registration")))
        lines.append("الانتهاء: " + str(rd.get("expiration")))
        lines.append("خوادم الأسماء: " + html.escape(", ".join(rd.get("nameservers") or [])))
    ips = r.get("dns", {}).get("ips")
    if ips:
        lines.append("العناوين: " + html.escape(", ".join(ips)))
    return "\n".join(lines)
