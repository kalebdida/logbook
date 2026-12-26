"""Yuki's voice: sweet by default, brutal when the owner asks; per account."""
from app import telegram as bot
from app.config import settings
from tests.test_accounts import admin_token, h, make_user, server  # noqa: F401  (server is a fixture)
from tests.test_telegram import TOKEN, connect, message, run, tg  # noqa: F401  (tg is a fixture)


def test_voice_is_sweet_by_default_and_saves_per_account(server):
    c = server
    admin = admin_token(c)
    friend = make_user(c, admin, "beti")
    assert c.get("/profile", headers=h(admin)).json()["voice"] == "sweet"
    r = c.put("/profile", json={"voice": "brutal"}, headers=h(admin))
    assert r.status_code == 200 and r.json()["voice"] == "brutal"
    assert c.get("/profile", headers=h(admin)).json()["voice"] == "brutal"
    assert c.get("/profile", headers=h(friend)).json()["voice"] == "sweet"          # only this account changes
    assert c.put("/profile", json={"voice": "toxic"}, headers=h(admin)).status_code == 422
    c.put("/profile", json={"pet_name": "Yuki"}, headers=h(admin))                   # other fields leave it alone
    assert c.get("/profile", headers=h(admin)).json() == {"birthday": None, "pet_name": "Yuki", "voice": "brutal"}


def test_backup_carries_the_voice(server):
    c = server
    admin = admin_token(c)
    c.put("/profile", json={"voice": "brutal"}, headers=h(admin))
    assert c.get("/backup", headers=h(admin)).json()["profile"]["voice"] == "brutal"


def test_telegram_yuki_talks_the_way_the_account_chose(server, tg, monkeypatch):
    c = server
    admin = admin_token(c)
    c.post("/telegram/setup", json={"token": TOKEN}, headers=h(admin))
    connect(c, h(admin), chat=41)
    systems = []

    async def fake_chat(messages, system, max_tokens, transport=None, search=False):
        systems.append(system)
        return "ok"
    settings.ai_provider, settings.ai_api_key = "anthropic", "test-key"
    monkeypatch.setattr(bot.ai, "chat", fake_chat)
    try:
        run(message(41, "hey"))
        assert "BRUTAL MODE" not in systems[-1] and "Warm, sweet" in systems[-1]
        c.put("/profile", json={"voice": "brutal"}, headers=h(admin))
        run(message(41, "hey again"))
        s = systems[-1]
        assert "FULL BRUTAL MODE" in s and "Warm, sweet" not in s
        assert "never who they are" in s and "drop the act completely" in s                 # the limits ride along
        assert "college counselor" in s and "[remember:" in s                         # nothing else was lost
    finally:
        settings.ai_provider, settings.ai_api_key = "", ""
