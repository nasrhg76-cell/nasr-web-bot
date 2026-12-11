import sys, os, re, socket, ipaddress
sys.path.insert(0, os.path.expanduser("~/nasr-web-bot"))
try:
    import dns_fix
except Exception:
    pass
import requests, validators, phonenumbers
from phonenumbers import geocoder, carrier, timezone
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
UA = {"User-Agent": "Mozilla/5.0"}

def get_json(url):
    r = requests.get(url, headers=UA, timeout=12)
    return r.json()

def s_phone(q):
    n = phonenumbers.parse(q, None)
    return {
        "صالح": phonenumbers.is_valid_number(n),
        "الدولة/المنطقة": geocoder.description_for_number(n, "ar"),
        "المشغل": carrier.name_for_number(n, "ar") or "غير معروف",
        "المناطق الزمنية": ", ".join(timezone.time_zones_for_number(n)),
        "الصيغة الدولية": phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
    }

def s_ip(q):
    ipaddress.ip_address(q)
    d = get_json("https://ipinfo.io/%s/json" % q)
    return {k: v for k, v in d.items()}

def s_website(q):
    host = re.sub(r"^https?://", "", q).split("/")[0]
    out = {"النطاق": host}
    try:
        out["IP"] = ", ".join(sorted({a[4][0] for a in socket.getaddrinfo(host, None)}))
    except Exception as e:
        out["IP"] = "تعذر الحل: %s" % e
    try:
        import whois
        w = whois.whois(host)
        for k in ("registrar", "creation_date", "expiration_date", "name_servers", "org", "country"):
            out["whois_" + k] = str(w.get(k))
    except Exception as e:
        out["whois"] = "تعذر: %s" % e
    return out

def s_email(q):
    ok = validators.email(q)
    out = {"صيغة صحيحة": bool(ok)}
    if ok:
        dom = q.split("@")[1]
        out["النطاق"] = dom
        try:
            import dns.resolver
            out["MX"] = ", ".join(str(x.exchange) for x in dns.resolver.resolve(dom, "MX"))
        except Exception as e:
            out["MX"] = "تعذر: %s" % e
    return out

def s_mac(q):
    r = requests.get("https://api.macvendors.com/" + q, headers=UA, timeout=12)
    return {"MAC": q, "الشركة المصنعة": r.text if r.ok else "غير معروف"}

def s_bitcoin(q):
    d = get_json("https://blockchain.info/rawaddr/%s?limit=0" % q)
    return {"العنوان": q, "الرصيد (ساتوشي)": d.get("final_balance"),
            "عدد المعاملات": d.get("n_tx"), "إجمالي المستلم": d.get("total_received"),
            "إجمالي المرسل": d.get("total_sent")}

def s_ipv6(q):
    a = ipaddress.IPv6Address(q)
    return {"العنوان": str(a), "مضغوط": a.compressed, "موسع": a.exploded,
            "محلي": a.is_private, "Multicast": a.is_multicast}

def s_links(q):
    from urllib.parse import quote
    e = quote(q)
    return {
        "Google": "https://www.google.com/search?q=" + e,
        "DuckDuckGo": "https://duckduckgo.com/?q=" + e,
        "Bing": "https://www.bing.com/search?q=" + e,
        "Brave": "https://search.brave.com/search?q=" + e,
    }

H = {"phone": s_phone, "ip": s_ip, "website": s_website, "email": s_email,
     "mac": s_mac, "bitcoin": s_bitcoin, "ipv6": s_ipv6}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/search", methods=["POST"])
def api_search():
    d = request.get_json(force=True)
    t, q = d.get("type", ""), (d.get("query", "") or "").strip()
    if not q:
        return jsonify({"error": "أدخل نص البحث"}), 400
    try:
        res = H.get(t, s_links)(q)
        if t not in H:
            res = dict(res)
        return jsonify({"type": t, "query": q, "results": res})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8001)
