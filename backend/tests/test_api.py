"""Walks the storyboard conversation end to end through the HTTP API."""


def test_storyboard_walkthrough(client, login):
    h, turn = login(language="en")
    assert turn["step"] == "full_name"

    def say(**body):
        r = client.post("/onboarding/reply", json=body, headers=h)
        assert r.status_code == 200, r.text
        return r.json()

    t = say(text="123")
    assert t["step"] == "full_name" and "doesn't look like a name" in t["messages"][0]
    t = say(text="sai vamsi rao")
    assert t["fields"]["full_name"] == "Sai Vamsi Rao" and t["step"] == "what_you_sell"

    t = say(text="Homemade mango pickles, papads and sweets")
    assert t["step"] == "categories" and t["multi"]
    assert [c["id"] for c in t["chips"] if c["selected"]] == ["food", "snacks"]
    t = say(chips=["food", "snacks"])
    assert t["fields"]["categories"] == ["food", "snacks"] and t["step"] == "store_name"

    t = say(text="abc")  # weak name: nudged, not blocked
    assert t["step"] == "store_name" and [c["id"] for c in t["chips"]][0] == "keep"
    t = say(text="Amma Pickles")
    assert t["fields"]["store_name"] == "Amma Pickles" and t["step"] == "logo"
    assert t["card"] == {"type": "logo_preview", "initials": "AP"}

    t = say(chips=["use_initials"])
    t = say(text="49000")
    assert t["step"] == "pincode" and "6 digits" in t["messages"][0]
    t = say(text="490006")
    assert t["fields"]["city"] == "Durg" and t["step"] == "area"
    assert "Maroda Bhilai" in [c["id"] for c in t["chips"]]
    t = say(text="maroda")  # typed, matched to the list
    assert t["fields"]["area"] == "Maroda Bhilai" and t["step"] == "door"
    t = say(text="G-pocket")
    t = say(text="30/A")
    assert t["step"] == "delivery_mode"

    t = say(text="dono")
    assert t["fields"]["delivery_mode"] == "both" and t["step"] == "delivery_radius"
    t = say(chips=["5"])

    t = say(text="saivamsi.dev.1025@gmal.com")
    assert t["step"] == "email" and "gmail.com" in t["messages"][0]
    t = say(chips=["yes"])
    assert t["fields"]["email"] == "saivamsi.dev.1025@gmail.com"

    t = say(chips=["no"])
    assert t["step"] == "review" and t["progress"]["done"] == t["progress"]["total"]

    # Edit from review: go back to the store name, change it, land on review again.
    t = client.post("/onboarding/edit/store_name", headers=h).json()
    assert t["step"] == "store_name"
    t = say(text="Amma Homemade Pickles")
    assert t["step"] == "review" and t["fields"]["logo"]["value"] == "AH"

    # The store can't be created without accepting the Terms.
    t = client.post("/onboarding/create-store", json={"accept_terms": False}, headers=h).json()
    assert t["step"] == "review" and t["store"] is None
    t = client.post("/onboarding/create-store", json={"accept_terms": True}, headers=h).json()
    assert t["store"]["link"].endswith("amma-homemade-pickles") and t["step"] == "product_name"
    assert client.post("/onboarding/edit/store_name", headers=h).status_code == 409

    t = say(text="Mango Pickle")
    t = say(text="180 for 500 g")
    assert t["step"] == "done" and t["fields"]["product"]["price"] == 180
    assert t["card"]["type"] == "store_link"


def test_resume_and_referral_link(client, login):
    h, turn = login(phone="9000000001", referral_code="sai2024", language="hi")
    assert "full name" in turn["messages"][0]  # Hindi was removed: unknown languages fall back to English
    client.post("/onboarding/reply", json={"text": "Ravi Kumar"}, headers=h)
    h2, turn = login(phone="9000000001")  # sign in again: same place, old token gone
    assert turn["step"] == "what_you_sell" and turn["fields"]["referral_code"] == "SAI2024"
    assert client.get("/onboarding", headers=h).status_code == 401


def test_store_name_taken(client, login):
    h, _ = login(phone="9000000002")
    for body in ({"text": "Meena Devi"}, {"text": "sarees"}, {"chips": ["sarees_dresses"]}, {"text": "Meena Sarees"}):
        t = client.post("/onboarding/reply", json=body, headers=h).json()
    assert t["step"] == "logo"
    from app import shopzzy
    shopzzy.create_store("9999999999", {"store_name": "Meena Sarees"})
    t = client.post("/onboarding/edit/store_name", headers=h).json()
    t = client.post("/onboarding/reply", json={"text": "meena  SAREES"}, headers=h).json()
    assert "already taken" in t["messages"][0]


def test_pincode_found_online_asks_city_and_area(client, login, monkeypatch):
    from app import pincode
    monkeypatch.setattr(pincode, "fetch_online",
                        lambda pin: {"city": None, "state": "Telangana", "areas": ["Ameerpet", "Begumpet", "Punjagutta"]})
    h, _ = login(phone="9000000005")
    say = lambda **b: client.post("/onboarding/reply", json=b, headers=h).json()
    for b in ({"text": "Ravi Kumar"}, {"text": "mobile phones and chargers"}, {"chips": ["mobile_accessories"]},
              {"text": "Ravi Mobiles"}, {"chips": ["later"]}):
        t = say(**b)
    t = say(text="989898")  # not in the pincode file: goes to the (faked) online lookup
    assert t["step"] == "city_state" and t["messages"] == ["That's in Telangana.", "Which town or city in Telangana?"]
    t = say(text="hyderabad")
    assert t["step"] == "area" and [c["id"] for c in t["chips"]] == ["Ameerpet", "Begumpet", "Punjagutta"]
    t = say(text="ameerpet")  # typed, matched to the list's spelling
    assert t["fields"]["area"] == "Ameerpet" and t["step"] == "door"
    t = say(text="12-2-34")
    assert t["messages"] == ["And the street or a landmark?"]


def test_pincode_retry_at_city_question(client, login, monkeypatch):
    from app import pincode
    monkeypatch.setattr(pincode, "fetch_online", lambda pin: None)
    h, _ = login(phone="9000000006")
    say = lambda **b: client.post("/onboarding/reply", json=b, headers=h).json()
    for b in ({"text": "Ravi Kumar"}, {"text": "pickles"}, {"chips": ["food"]}, {"text": "Ravi Pickles"}, {"chips": ["later"]}):
        say(**b)
    t = say(text="989898")  # unknown pincode
    assert t["step"] == "city_state"
    t = say(text="979797")  # still unknown: asked again, not skipped
    assert t["step"] == "city_state" and t["fields"]["pincode"] == "979797"
    t = say(text="532127")  # a real one: found now
    assert t["fields"]["city"] == "Srikakulam" and t["step"] == "area"


def test_upload_checks(client, login):
    h, _ = login(phone="9000000003")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 10
    r = client.post("/onboarding/uploads/logo", files={"file": ("x.png", png)}, headers=h)
    assert r.status_code == 200 and r.json()["fields"]["logo"]["url"].endswith(".png")
    r = client.post("/onboarding/uploads/logo", files={"file": ("x.png", b"<script>")}, headers=h)
    assert r.status_code == 415
    r = client.post("/onboarding/uploads/product", files={"file": ("x.png", png)}, headers=h)
    assert r.status_code == 409


def test_otp_guards(client):
    assert client.post("/auth/otp/send", json={"phone": "123"}).status_code == 422
    assert client.post("/auth/otp/send", json={"phone": "9000000004"}).status_code == 200
    assert client.post("/auth/otp/send", json={"phone": "9000000004"}).status_code == 429
    for _ in range(5):
        assert client.post("/auth/otp/verify", json={"phone": "9000000004", "otp": "000000"}).status_code == 401
    # Locked after 5 wrong tries, even with the right code.
    assert client.post("/auth/otp/verify", json={"phone": "9000000004", "otp": "123456"}).status_code == 401
