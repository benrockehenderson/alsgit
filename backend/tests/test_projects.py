import pytest


def log_in(client, email):
    client.post("/auth/register", json={"email": email, "password": "secret123"})
    client.post("/auth/login", json={"email": email, "password": "secret123"})


def test_create_project_returns_it(client):
    log_in(client, "ben@example.com")

    response = client.post("/projects", json={"name": "  Summer track  "})

    assert response.status_code == 201
    assert response.get_json() == {"id": 1, "name": "Summer track"}


def test_created_project_is_listed(client):
    log_in(client, "ben@example.com")
    client.post("/projects", json={"name": "Summer track"})
    client.post("/projects", json={"name": "Winter track"})

    response = client.get("/projects")

    assert response.status_code == 200
    assert response.get_json() == {
        "projects": [{"id": 1, "name": "Summer track"}, {"id": 2, "name": "Winter track"}]
    }


def test_list_shows_only_my_projects(client, app):
    log_in(client, "ben@example.com")
    client.post("/projects", json={"name": "Ben's track"})

    other = app.test_client()
    log_in(other, "alice@example.com")
    other.post("/projects", json={"name": "Alice's track"})

    assert client.get("/projects").get_json() == {"projects": [{"id": 1, "name": "Ben's track"}]}
    assert other.get("/projects").get_json() == {"projects": [{"id": 2, "name": "Alice's track"}]}


@pytest.mark.parametrize("body", [None, [1, 2], {}, {"name": 5}, {"name": "   "}])
def test_create_project_rejects_missing_or_invalid_name(client, body):
    log_in(client, "ben@example.com")

    response = client.post("/projects", json=body)

    assert response.status_code == 400


def test_member_gets_project(client):
    log_in(client, "ben@example.com")
    client.post("/projects", json={"name": "Summer track"})

    response = client.get("/projects/1")

    assert response.status_code == 200
    assert response.get_json() == {"id": 1, "name": "Summer track"}


def test_non_member_gets_404(client, app):
    log_in(client, "ben@example.com")
    client.post("/projects", json={"name": "Summer track"})

    other = app.test_client()
    log_in(other, "alice@example.com")
    response = other.get("/projects/1")

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_missing_project_gets_404(client):
    log_in(client, "ben@example.com")

    response = client.get("/projects/99")

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_projects_require_login(client):
    assert client.post("/projects", json={"name": "Summer track"}).status_code == 401
    assert client.get("/projects").status_code == 401
    assert client.get("/projects/1").status_code == 401
