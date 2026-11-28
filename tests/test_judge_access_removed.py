import pytest

from deployment.demo_app import main
from deployment.demo_app.database import hash_password
from test_demo import client, login


def test_judge_links_and_disclosure_cookies_no_longer_open_access(client, monkeypatch):
    monkeypatch.setenv("CATATRIAGE_JUDGE_KEY", "unused-legacy-competition-key-value")
    client.cookies.set("catatriage_judge_access", "legacy-cookie", path="/login")
    page = client.get("/login#judge=obsolete-invitation")
    assert page.status_code == 200
    assert page.text.count('class="portal-card"') == 2
    for removed in ("Competition judge access", "competition-access.js", "judge.admin", "judge.doctor"):
        assert removed not in page.text
    assert client.get("/login/judges").status_code == 404
    assert client.post("/login/judges", data={"access_code": "obsolete-invitation"}).status_code in {404, 405}
    assert client.get("/static/competition-access.js").status_code == 404
    assert client.get("/admin", follow_redirects=False).status_code == 303
    login(client, "admin.nila", "demo-admin")
    assert client.get("/admin").status_code == 200
    login(client)
    assert client.get("/doctor").status_code == 200


@pytest.mark.parametrize("username,role", [
    ("judge.admin", "admin"), ("judge.doctor", "doctor"), ("judge.tech", "technician"),
])
def test_old_judge_passwords_aliases_and_signed_sessions_are_rejected(client, username, role):
    password = "test-retired-password"
    alias = "retired-" + username.replace(".", "-")
    with main.connection() as con:
        con.execute("PRAGMA ignore_check_constraints=ON")
        con.execute("INSERT INTO users VALUES(?,?,?,?)", (username, "Former reviewer", role, hash_password(password)))
        con.execute("INSERT INTO account_login_names VALUES(?,?,?)", (username, alias, "test"))
        if role == "doctor":
            con.execute("""INSERT INTO doctor_profiles(username,display_name,mobile,work_start,work_end,working_days)
                VALUES(?, 'Former reviewer', '', '08:00', '17:00', 'Mon,Tue,Wed,Thu,Fri')""", (username,))
    client.get("/login")
    csrf = client.cookies["catatriage_csrf"]
    for name in (username, alias):
        rejected = client.post("/login", data={"username": name, "password": password, "csrf": csrf})
        assert "Those credentials do not match" in rejected.context["error"]
        assert "catatriage_session" not in client.cookies
    mobile = client.post("/api/mobile/login", data={"username": alias, "password": password, "csrf": csrf})
    assert mobile.status_code == 401
    if role == "doctor":
        changed = client.post("/login/doctor/password", data={
            "username": alias, "current_password": password,
            "new_password": "different-test-password", "confirmation": "different-test-password", "csrf": csrf,
        })
        assert changed.status_code == 400
    token = main.make_session(username, role, "Former reviewer")
    client.cookies.set("catatriage_session", token)
    for path in ("/admin", "/doctor", "/cases", "/calendar"):
        assert client.get(path, follow_redirects=False).status_code == 303
    for path in ("/api/mobile/me", "/api/assistant/menu", "/api/surgery/pending"):
        assert client.get(path).status_code == 401
