"""Start the demo server (API + built frontend) with fixed DNS answers for 5 fictional company domains.

Only these reserved .example domains answer MX, SPF and DMARC, the same answers as make_fixture_dns in
tests/conftest.py. Every other .example name (and its _dmarc. record) is NXDOMAIN without a network
call: .example is reserved by RFC 2606 and never exists. WHOIS/RDAP return None for every .example
name without a network call. Every non-.example name goes to the real resolver and the real
WHOIS/RDAP lookups. Run by run_demo.bat / run_demo.ps1 after the demo environment is set.

Usage (from the project root):
    .\\.venv\\Scripts\\python.exe scripts\\run_demo_server.py [--host 127.0.0.1] [--port 8000]
"""
import argparse
import sys
from pathlib import Path

import dns.resolver

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services import domain_verification as dv  # noqa: E402

DEMO_DOMAINS = frozenset({
    "emberlakeanalytics.example",
    "brightpathedtech.example",
    "quillmeresoftware.example",
    "tarnwicklogistics.example",
    "halvornfintech.example",
})
BANNER = ("DEMO: fixed DNS answers for 5 fictional .example domains; every other .example domain answers "
          "'does not exist'; all other lookups are live.")


class _Txt:
    def __init__(self, value: str):
        self.strings = [value.encode()]


def _demo_base(name) -> str:
    host = str(name).lower().rstrip(".")
    return host[len("_dmarc."):] if host.startswith("_dmarc.") else host


def _is_example(base: str) -> bool:
    return base == "example" or base.endswith(".example")


def install_demo_dns() -> None:
    """Patch domain_verification: DEMO_DOMAINS get fixed answers, other .example names NXDOMAIN, the rest live."""
    live_resolve = dv._resolver.resolve
    live_whois, live_rdap = dv._whois_creation_date, dv._rdap_creation_date

    def resolve(name, rtype, *args, **kwargs):
        host = str(name).lower().rstrip(".")
        base = _demo_base(host)
        if not _is_example(base):
            return live_resolve(name, rtype, *args, **kwargs)
        if base not in DEMO_DOMAINS:
            raise dns.resolver.NXDOMAIN()
        if rtype == "MX" and base == host:
            return [object()]
        if rtype == "TXT":
            return [_Txt("v=DMARC1; p=reject" if host.startswith("_dmarc.") else "v=spf1 -all")]
        raise dns.resolver.NoAnswer()

    def whois(domain):
        return None if _is_example(_demo_base(domain)) else live_whois(domain)

    def rdap(domain):
        return None if _is_example(_demo_base(domain)) else live_rdap(domain)

    dv._resolver.resolve = resolve
    dv._whois_creation_date = whois
    dv._rdap_creation_date = rdap


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo server with fixed DNS answers for 5 fictional domains.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    install_demo_dns()
    print(BANNER, flush=True)

    import uvicorn
    from app.main import app
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
