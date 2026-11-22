import pytest


def test_register_creates_user(client):
    response = client.post(
        "/auth/register", json={"email": " Ben@Example.com ", "password": "secret123"}
    )

    assert response.status_code == 201
    assert response.get_json() == {"user_id": 1, "email": "ben@example.com"}


def test_register_rejects_duplicate_email(client):
    client.post("/auth/register", json={"email": "ben@example.com", "password": "secret123"})

    response = client.post(
        "/auth/register", json={"email": "BEN@example.com", "password": "other456"}
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        None,
        [1, 2],
        {},
        {"email": "ben@example.com"},
        {"email": 5, "password": "secret123"},
        {"email": "   ", "password": "secret123"},
        {"email": "ben@example.com", "password": ""},
    ],
)
def test_register_rejects_missing_or_invalid_fields(client, body):
    response = client.post("/auth/register", json=body)

    assert response.status_code == 400


BEN = {"email": "ben@example.com", "password": "secret123"}


def test_login_succeeds_and_sets_session_cookie(client):
    client.post("/auth/register", json=BEN)

    response = client.post("/auth/login", json=BEN)

    assert response.status_code == 200
    assert response.get_json() == {"user_id": 1, "email": "ben@example.com"}
    assert client.get_cookie("session") is not None


def test_session_cookie_is_httponly_and_samesite_lax(client):
    client.post("/auth/register", json=BEN)

    response = client.post("/auth/login", json=BEN)

    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_login_rejects_wrong_password(client):
    client.post("/auth/register", json=BEN)

    response = client.post("/auth/login", json={"email": BEN["email"], "password": "wrong"})

    assert response.status_code == 401
    assert response.get_json() == {"error": "invalid email or password"}
    assert client.get_cookie("session") is None


def test_login_gives_same_error_for_unknown_email(client):
    response = client.post("/auth/login", json={"email": "nobody@example.com", "password": "x"})

    assert response.status_code == 401
    assert response.get_json() == {"error": "invalid email or password"}


def test_logout_clears_session(client):
    client.post("/auth/register", json=BEN)
    client.post("/auth/login", json=BEN)

    response = client.post("/auth/logout")

    assert response.status_code == 204
    assert client.get_cookie("session") is None
