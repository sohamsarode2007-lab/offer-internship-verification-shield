"""All 13 demo letters through scripts/run_demo_server.install_demo_dns() on a network whose resolver times out.

Every live DNS query raises dns.exception.Timeout (a network that cannot reach a resolver). The demo
launcher must still answer the 5 fictional company domains itself and give NXDOMAIN for every other
.example name (RFC 2606: .example never exists), so each letter scores exactly as in
tests/test_demo_letter_scores.py.
"""
import dns.exception
import pytest

from app.services import domain_verification as dv
from scripts import run_demo_server
from test_demo_letter_scores import CASES, DEMO
from test_demo_seed import seeded  # noqa: F401  (fixture: simulated VIT Pune reports, DEMO_MODE=1)


def test_cases_cover_every_demo_letter():
    assert sorted(stem for stem, _, _ in CASES) == sorted(p.stem for p in DEMO.glob("*.txt"))
    assert len(CASES) == 13


@pytest.fixture
def bad_network_client(demo_client, seeded, monkeypatch):  # noqa: F811
    live_dns = []

    def timeout(name, rtype, *args, **kwargs):
        live_dns.append((str(name), rtype))
        raise dns.exception.Timeout()

    monkeypatch.setattr(dv._resolver, "resolve", timeout)
    run_demo_server.install_demo_dns()
    return demo_client, live_dns


@pytest.mark.parametrize("stem,band,score", CASES, ids=[c[0] for c in CASES])
def test_demo_letter_scores_with_live_dns_timing_out(bad_network_client, stem, band, score):
    client, live_dns = bad_network_client
    r = client.post("/analyze", data={"text": (DEMO / f"{stem}.txt").read_text(encoding="utf-8")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["risk_band"], body["overall_risk_score"]) == (band, score)
    assert not [name for name, _ in live_dns if name.rstrip(".").endswith(".example")]
