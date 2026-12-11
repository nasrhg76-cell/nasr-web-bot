import json, urllib.request, urllib.parse
import dns.resolver, dns.rdata, dns.rdataclass, dns.rdatatype, dns.name

_ENDPOINTS = ["https://1.1.1.1/dns-query", "https://8.8.8.8/resolve"]

def _doh(name, rtype):
    last = None
    for ep in _ENDPOINTS:
        try:
            url = f"{ep}?name={urllib.parse.quote(str(name))}&type={rtype}"
            req = urllib.request.Request(url, headers={"accept": "application/dns-json"})
            return json.loads(urllib.request.urlopen(req, timeout=15).read())
        except Exception as e:
            last = e
    raise RuntimeError(f"DoH failed: {last}")

_orig_init = dns.resolver.Resolver.__init__

def _init(self, filename="/etc/resolv.conf", configure=True):
    try:
        _orig_init(self, filename, configure)
    except dns.resolver.NoResolverConfiguration:
        _orig_init(self, filename, False)
        self.nameservers = ["1.1.1.1", "8.8.8.8"]

def _resolve(self, qname, rdtype="A", *args, **kwargs):
    rt = dns.rdatatype.from_text(rdtype) if isinstance(rdtype, str) else rdtype
    d = _doh(qname, dns.rdatatype.to_text(rt))
    if d.get("Status") == 3:
        raise dns.resolver.NXDOMAIN(qnames=[dns.name.from_text(str(qname))])
    out = []
    for a in d.get("Answer", []):
        if a.get("type") == rt:
            out.append(dns.rdata.from_text(dns.rdataclass.IN, rt, a["data"]))
    if not out:
        raise dns.resolver.NoAnswer()
    return out

dns.resolver.Resolver.__init__ = _init
dns.resolver.Resolver.resolve = _resolve
dns.resolver.Resolver.query = _resolve
dns.resolver.resolve = lambda q, r="A", *a, **k: _resolve(None, q, r)
