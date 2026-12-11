import dns.resolver

_orig_init = dns.resolver.Resolver.__init__

def _init(self, filename="/etc/resolv.conf", configure=True):
    try:
        _orig_init(self, filename, configure)
    except dns.resolver.NoResolverConfiguration:
        _orig_init(self, filename, False)
        self.nameservers = ["8.8.8.8", "1.1.1.1"]

dns.resolver.Resolver.__init__ = _init
dns.resolver.default_resolver = dns.resolver.Resolver()
