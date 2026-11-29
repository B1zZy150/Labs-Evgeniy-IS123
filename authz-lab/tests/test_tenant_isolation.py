import itertools
import pytest
import requests
from conftest import BASE_URL, Client, PERSONAS

ACME = ["alice", "bob", "carol", "dave"]
GLOBEX = ["erin", "frank", "grace", "heidi"]

ACME_OBJECTS = [
    "/projects/1", "/projects/2", "/projects/1/tasks", "/projects/2/tasks",
    "/tasks/1", "/tasks/2", "/tasks/3", "/tasks/1/comments", "/tasks/3/comments",
    "/users/1", "/users/2", "/reports/project/1", "/reports/project/2",
]

GLOBEX_OBJECTS = [
    "/projects/3", "/projects/4", "/projects/3/tasks", "/projects/4/tasks",
    "/tasks/4", "/tasks/5", "/tasks/4/comments", "/tasks/5/comments",
    "/users/5", "/users/6", "/reports/project/3", "/reports/project/4",
]

@pytest.mark.parametrize("who, path", list(itertools.product(ACME, GLOBEX_OBJECTS)))
def test_acme_cannot_read_globex(who, path):
    requests.post(BASE_URL + "/_reset", timeout=5)
    resp = Client(PERSONAS[who]).get(path)
    assert resp.status_code in (403, 404), f"{who} GET {path} -> {resp.status_code}"


@pytest.mark.parametrize("who, path", list(itertools.product(GLOBEX, ACME_OBJECTS)))
def test_globex_cannot_read_acme(who, path):
    requests.post(BASE_URL + "/_reset", timeout=5)
    resp = Client(PERSONAS[who]).get(path)
    assert resp.status_code in (403, 404), f"{who} GET {path} -> {resp.status_code}"



MUTATIONS_TO_GLOBEX = [
    ("PATCH", "/projects/3", {"name": "hacked"}),
    ("PUT", "/projects/3", {"name": "hacked", "description": "x"}),
    ("DELETE", "/projects/3", None),
    ("POST", "/projects/3/members", {"user_id": 3}),
    ("POST", "/projects/3/tasks", {"title": "hacked"}),
    ("PATCH", "/tasks/4", {"status": "done"}),
    ("POST", "/tasks/4/comments", {"text": "hacked"}),
]

MUTATIONS_TO_ACME = [
    ("PATCH", "/projects/1", {"name": "hacked"}),
    ("PUT", "/projects/1", {"name": "hacked", "description": "x"}),
    ("DELETE", "/projects/1", None),
    ("POST", "/projects/1/members", {"user_id": 7}),
    ("POST", "/projects/1/tasks", {"title": "hacked"}),
    ("PATCH", "/tasks/1", {"status": "done"}),
    ("POST", "/tasks/1/comments", {"text": "hacked"}),
]

@pytest.mark.parametrize(
    "who, mutation",
    list(itertools.product(ACME, MUTATIONS_TO_GLOBEX))
    + list(itertools.product(GLOBEX, MUTATIONS_TO_ACME)),
)
def test_cannot_mutate_foreign_tenant(who, mutation):
    method, path, body = mutation
    requests.post(BASE_URL + "/_reset", timeout=5)
    resp = Client(PERSONAS[who]).request(method, path, json=body)
    assert resp.status_code in (403, 404), f"{who} {method} {path} -> {resp.status_code}"

@pytest.mark.parametrize("who", ["alice", "bob"])
def test_acme_cannot_reference_globex_ids_in_body(who):
    requests.post(BASE_URL + "/_reset", timeout=5)
    client = Client(PERSONAS[who])

    assert client.post("/projects/1/members", json={"user_id": 5}).status_code in (400, 403, 404)
    assert client.post("/projects/1/tasks", json={"title": "t", "assignee_id": 5}).status_code in (400, 403, 404)
    assert client.patch("/tasks/1", json={"assignee_id": 5}).status_code in (400, 403, 404)

    r_proj = client.post("/projects", json={"name": "p", "tenant_id": 2})
    if r_proj.status_code in (200, 201):
        assert r_proj.json()["tenant_id"] == 1
    else:
        assert r_proj.status_code in (400, 403, 404)


@pytest.mark.parametrize("who", ["erin", "frank"])
def test_globex_cannot_reference_acme_ids_in_body(who):
    requests.post(BASE_URL + "/_reset", timeout=5)
    client = Client(PERSONAS[who])

    assert client.post("/projects/3/members", json={"user_id": 1}).status_code in (400, 403, 404)
    assert client.post("/projects/3/tasks", json={"title": "t", "assignee_id": 1}).status_code in (400, 403, 404)
    assert client.patch("/tasks/4", json={"assignee_id": 1}).status_code in (400, 403, 404)

    r_proj = client.post("/projects", json={"name": "p", "tenant_id": 1})
    if r_proj.status_code in (200, 201):
        assert r_proj.json()["tenant_id"] == 2
    else:
        assert r_proj.status_code in (400, 403, 404)