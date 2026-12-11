import html
import requests

URL = "http://127.0.0.1:8001/api/search"
TYPES = ("ip", "ipv6", "website", "email", "phone", "mac")


def run(text):
    parts = text.split(maxsplit=2)
    if len(parts) < 3 or parts[1].lower() not in TYPES:
        return "الصيغة: <code>/osent النوع القيمة</code>\nالأنواع: " + " ، ".join(TYPES)
    q_type, query = parts[1].lower(), parts[2].strip()
    try:
        r = requests.post(URL, json={"type": q_type, "query": query}, timeout=25)
        data = r.json()
    except Exception:
        return "⚠️ خادم OSENT لا يعمل أو لم يرد."
    if "error" in data:
        return "⚠️ " + html.escape(str(data["error"]))
    res = data.get("results", {})
    if not res:
        return "لا توجد نتائج."
    lines = ["🔎 <b>%s</b>: <code>%s</code>" % (q_type, html.escape(query))]
    for k, v in res.items():
        lines.append("• %s: %s" % (html.escape(str(k)), html.escape(str(v))))
    return "\n".join(lines)[:3900]
