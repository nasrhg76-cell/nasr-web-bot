import re, json, ipaddress, urllib.request
from domain_recon import run

def _get(url, as_json=True):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        body = r.read().decode("utf-8", "replace")
    return json.loads(body) if as_json else body

def ip_info(q):
    try:
        ipaddress.ip_address(q)
    except ValueError:
        return "عنوان IP غير صحيح. مثال: /ip 8.8.8.8"
    try:
        d = _get(f"https://rdap.org/ip/{q}")
    except Exception as e:
        return "تعذر الجلب: " + str(e)[:100]
    keys = ("handle", "name", "type", "country", "startAddress", "endAddress")
    return "\n".join(f"{k}: {d.get(k)}" for k in keys)

def mac_info(q):
    if not re.fullmatch(r"([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", q):
        return "عنوان MAC غير صحيح. مثال: /mac 44:38:39:ff:ef:57"
    try:
        return f"{q}\nالشركة: " + _get(f"https://api.macvendors.com/{q}", as_json=False)
    except Exception as e:
        return "تعذر الجلب: " + str(e)[:100]

def domain_info(q):
    q = q.lower().replace("https://", "").replace("http://", "").split("/")[0]
    if "." not in q:
        return "اكتب نطاقاً صحيحاً. مثال: /domain example.com"
    r = run(q)
    rd = r.get("rdap", {})
    if r.get("rdap_error"):
        return q + "\nRDAP: " + r["rdap_error"]
    return "\n".join([q,
        "الحالة: " + ", ".join(rd.get("status") or []),
        "التسجيل: " + str(rd.get("registration")),
        "الانتهاء: " + str(rd.get("expiration")),
        "خوادم الأسماء: " + ", ".join(rd.get("nameservers") or [])])

import socket

def net_all(q):
    q = q.strip()
    if not q:
        return "اكتب هدفاً. أمثلة: /net 8.8.8.8 أو /net example.com أو /net 44:38:39:ff:ef:57"
    try:
        ipaddress.ip_address(q)
        return "🛰 معلومات IP\n" + ip_info(q)
    except ValueError:
        pass
    if re.fullmatch(r"([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", q):
        return "🔌 معلومات MAC\n" + mac_info(q)
    host = q.lower().replace("https://", "").replace("http://", "").split("/")[0]
    parts = ["🌍 معلومات النطاق\n" + domain_info(host)]
    try:
        ips = sorted({a[4][0] for a in socket.getaddrinfo(host, None)})
    except Exception:
        ips = []
    if ips:
        parts.append("🌐 عناوين IP: " + ", ".join(ips[:6]))
        parts.append("🛰 معلومات أول IP\n" + ip_info(ips[0]))
    return "\n\n".join(parts)
