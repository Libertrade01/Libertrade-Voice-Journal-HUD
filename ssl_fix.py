"""Work around Windows SSL MITM / missing issuer certs for httpx clients."""
import httpx

_orig_init = httpx.Client.__init__


def _init_unverified(self, *args, **kwargs):
    kwargs.setdefault('verify', False)
    return _orig_init(self, *args, **kwargs)


httpx.Client.__init__ = _init_unverified
