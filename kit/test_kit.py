import kit

CLIENT_DOMAINS = ("client_relations", "agencies", "companies")


def test_three_domains_have_five_entries_each():
    r = kit.resources()["domains"]
    for d in CLIENT_DOMAINS:
        assert len(r[d]) >= 5 and all(e["url"] for e in r[d]), d


def test_every_copy_kind_cites_a_client_relations_entry():
    doc = kit.load()
    assert set(doc["copy_kinds"]) == {"follow_up", "scheduling", "proposal", "payment_ask", "onboarding"}
    for k in doc["copy_kinds"]:
        assert kit.entry_for(k, doc)["domain"] == "client_relations"
