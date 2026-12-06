

def test_registrable_domain_uses_the_public_suffix_list():
    from app.services.domain_verification import registrable_domain
    assert registrable_domain("careers.company.com.br") == ("company.com.br", "company")
    assert registrable_domain("mail.tcs-x.co.in") == ("tcs-x.co.in", "tcs-x")
    assert registrable_domain("a.b.example.co.za") == ("example.co.za", "example")
    assert registrable_domain("hr.example.com.au") == ("example.com.au", "example")
    assert registrable_domain("example.com") == ("example.com", "example")


def test_registrable_domain_of_a_bare_public_suffix_does_not_crash():
    from app.services.domain_verification import registrable_domain
    assert registrable_domain("com.br")[0] == "com.br"
    assert registrable_domain("localhost")[0] == "localhost"


def test_two_brazilian_subdomains_share_a_registrable_domain_but_two_companies_do_not():
    from app.services.domain_verification import registrable_domain
    assert registrable_domain("a.firm-one.com.br")[0] != registrable_domain("a.firm-two.com.br")[0]


def test_separate_sites_on_shared_hosting_are_not_grouped_together():
    from app.services.domain_verification import registrable_domain
    assert registrable_domain("recruiter-a.github.io") == ("recruiter-a.github.io", "recruiter-a")
    assert registrable_domain("recruiter-b.github.io")[0] != registrable_domain("recruiter-a.github.io")[0]
    assert registrable_domain("jobs.foo.blogspot.com")[0] == "foo.blogspot.com"
    assert registrable_domain("foo.blogspot.com")[0] != registrable_domain("bar.blogspot.com")[0]
    assert registrable_domain("www.acme-careers.vercel.app")[0] == "acme-careers.vercel.app"
