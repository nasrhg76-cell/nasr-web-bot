import sys, json, socket, urllib.request

def rdap(domain):
    req = urllib.request.Request(f"https://rdap.org/domain/{domain}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        d = json.load(r)
    out = {"name": d.get("ldhName"), "status": d.get("status"), "nameservers": [n.get("ldhName") for n in d.get("nameservers", [])]}
    for e in d.get("events", []):
        out[e.get("eventAction")] = e.get("eventDate")
    return out

def dns(domain):
    try:
        infos = socket.getaddrinfo(domain, None)
        ips = sorted({i[4][0] for i in infos})
        return {"ips": ips}
    except Exception as e:
        return {"note": "DNS غير متاح على هذه الشبكة", "detail": str(e)[:60]}


def run(domain):
    domain = domain.strip().lower()
    res = {"domain": domain, "dns": dns(domain)}
    try:
        res["rdap"] = rdap(domain)
    except Exception as e:
        res["rdap_error"] = str(e)[:150]
    return res

if __name__ == "__main__":
    targets = sys.argv[1:] or [l.strip() for l in sys.stdin if l.strip()]
    for t in targets:
        print(json.dumps(run(t), ensure_ascii=False, indent=2))
