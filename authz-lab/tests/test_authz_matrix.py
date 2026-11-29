"""
СТАРТОВЫЙ набор тестов авторизации.

Здесь несколько примеров разных видов. Ваша задача: превратить это в ПОЛНУЮ матрицу
прав для всех эндпоинтов и ролей (см. ASSIGNMENT.md, шаг 2 и 3).

Тест, который падает на исходном сервере, это находка. Тест должен пройти после
вашего исправления.
"""
import pytest

from helpers import assert_denied, assert_no_secrets

ALL = ["anon", "alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi"]

CASES = [
    ("GET", "/users/me", None, {"alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi"}, 200),
    ("PATCH", "/users/me", {"name": "Updated Me"}, {"alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi"}, 200),
    ("GET", "/users", None, {"alice", "bob", "erin", "frank"}, 200),
    ("GET", "/users/3", None, {"alice", "bob", "carol"}, 200),
    ("GET", "/users/1", None, {"alice", "bob"}, 200),
    ("GET", "/users/7", None, {"erin", "frank", "grace"}, 200),
    ("POST", "/users", {"email": "new_m@test.local", "password": "password123", "role": "member"}, {"alice", "erin"}, 201),

    ("GET", "/projects", None, {"alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi"}, 200),
    ("POST", "/projects", {"name": "New Project"}, {"alice", "bob", "erin", "frank"}, 201),
    ("GET", "/projects/1", None, {"alice", "bob", "carol", "dave"}, 200),
    ("GET", "/projects/2", None, {"alice", "bob"}, 200),
    ("GET", "/projects/3", None, {"erin", "frank", "grace", "heidi"}, 200),
    ("GET", "/projects/4", None, {"erin", "frank"}, 200),
    ("PATCH", "/projects/1", {"name": "Patched Project"}, {"alice", "bob"}, 200),
    ("PUT", "/projects/1", {"name": "Put Project", "description": "desc"}, {"alice", "bob"}, 200),
    ("DELETE", "/projects/1", None, {"alice"}, 204),
    ("POST", "/projects/1/members", {"user_id": 2}, {"alice", "bob"}, 200),
    ("PATCH", "/projects/3", {"name": "Patched Globex"}, {"erin", "frank"}, 200),
    ("PUT", "/projects/3", {"name": "Put Globex", "description": "desc"}, {"erin", "frank"}, 200),
    ("DELETE", "/projects/3", None, {"erin"}, 204),
    ("POST", "/projects/3/members", {"user_id": 7}, {"erin", "frank"}, 200),

    ("GET", "/projects/1/tasks", None, {"alice", "bob", "carol", "dave"}, 200),
    ("GET", "/projects/2/tasks", None, {"alice", "bob"}, 200),
    ("GET", "/projects/3/tasks", None, {"erin", "frank", "grace", "heidi"}, 200),
    ("POST", "/projects/1/tasks", {"title": "New Task"}, {"alice", "bob", "carol"}, 201),
    ("POST", "/projects/2/tasks", {"title": "Audit Task"}, {"alice", "bob"}, 201),
    ("POST", "/projects/3/tasks", {"title": "Globex Task"}, {"erin", "frank", "grace"}, 201),
    ("GET", "/tasks/1", None, {"alice", "bob", "carol", "dave"}, 200),
    ("GET", "/tasks/3", None, {"alice", "bob"}, 200),
    ("GET", "/tasks/4", None, {"erin", "frank", "grace", "heidi"}, 200),
    ("PATCH", "/tasks/1", {"status": "in_progress"}, {"alice", "bob", "carol"}, 200),
    ("PATCH", "/tasks/2", {"status": "done"}, {"alice", "bob"}, 200),
    ("PATCH", "/tasks/4", {"status": "in_progress"}, {"erin", "frank", "grace"}, 200),
    ("GET", "/tasks/1/comments", None, {"alice", "bob", "carol", "dave"}, 200),
    ("GET", "/tasks/3/comments", None, {"alice", "bob"}, 200),
    ("GET", "/tasks/4/comments", None, {"erin", "frank", "grace", "heidi"}, 200),
    ("POST", "/tasks/1/comments", {"text": "New comment"}, {"alice", "bob", "carol"}, 201),
    ("POST", "/tasks/3/comments", {"text": "Audit comment"}, {"alice", "bob"}, 201),
    ("POST", "/tasks/4/comments", {"text": "Globex comment"}, {"erin", "frank", "grace"}, 201),

    ("GET", "/reports/project/1", None, {"alice", "bob", "carol", "dave"}, 200),
    ("GET", "/reports/project/2", None, {"alice", "bob"}, 200),
    ("GET", "/reports/project/3", None, {"erin", "frank", "grace", "heidi"}, 200),
    ("GET", "/admin/stats", None, {"alice", "erin"}, 200),
]
def expand(cases):
    for method, path, body, allowed, ok in cases:
        for who in ALL:
            if who == "anon":
                yield who, method, path, body, {401}
            elif who in allowed:
                yield who, method, path, body, {ok}
            else:
                yield who, method, path, body, {403, 404}

# --------------------------------------------------------------------------
# 1. Матрица: (кто, метод, путь, тело, допустимые коды ответа)
#    Персоны: anon, alice (owner), bob (manager), carol (member), dave (guest) в Acme;
#    erin, frank, grace, heidi в Globex.
# --------------------------------------------------------------------------
MATRIX = [
    # аутентификация
    ("anon", "GET", "/projects", None, {401}),
    ("anon", "GET", "/users/me", None, {401}),
    # видимость проектов
    ("alice", "GET", "/projects/1", None, {200}),
    ("carol", "GET", "/projects/1", None, {200}),
    ("carol", "GET", "/projects/2", None, {404}),      # не участник проекта 2
    ("bob", "GET", "/projects/3", None, {404}),        # проект чужого тенанта
    # операции по ролям
    ("dave", "POST", "/projects/1/tasks", {"title": "x"}, {403}),
    ("carol", "POST", "/projects/1/tasks", {"title": "x"}, {201}),
    ("carol", "DELETE", "/projects/1", None, {403}),
    ("alice", "DELETE", "/projects/1", None, {204}),
    # чужие объекты
    ("bob", "GET", "/tasks/4", None, {404}),           # задача тенанта Globex
    ("carol", "GET", "/users/5", None, {404}),         # пользователь тенанта Globex
]+ list(expand(CASES))


@pytest.mark.parametrize(
    "who, method, path, body, expected",
    MATRIX,
    ids=[f"{w}-{m}-{p}" for w, m, p, _b, _e in MATRIX],
)
def test_matrix(request, who, method, path, body, expected):
    client = request.getfixturevalue(who)
    resp = client.request(method, path, json=body)
    assert resp.status_code in expected, (
        f"{who} {method} {path}: ожидалось {sorted(expected)}, получено {resp.status_code}: {resp.text[:200]}"
    )


# --------------------------------------------------------------------------
# 2. Тесты на свойства: проверяем не код ответа, а то, что НЕ должно произойти
# --------------------------------------------------------------------------
def test_member_cannot_become_owner_via_profile(carol):
    """PATCH /users/me не должен менять роль (допустимо игнорировать поле или вернуть 400)."""
    carol.patch("/users/me", json={"name": "Carol C.", "role": "owner"})
    me = carol.get("/users/me").json()
    assert me["role"] == "member"


def test_user_list_hides_secrets(bob):
    """Список пользователей не должен содержать пароли и ключи."""
    resp = bob.get("/users")
    assert resp.status_code == 200
    assert_no_secrets(resp.json())


def test_guest_cannot_post_comments(dave):
    """Гость видит проект 1, но не может комментировать задачи."""
    assert_denied(dave.post("/tasks/1/comments", json={"text": "hi"}))


# --------------------------------------------------------------------------
# 3. TODO: ваши тесты ниже
# --------------------------------------------------------------------------
def test_no_secrets_in_other_user_endpoints(alice, carol):
    assert_no_secrets(alice.get("/users/me").json(), "GET /users/me")
    assert_no_secrets(carol.get("/users/3").json(), "GET /users/3")

    r_user = alice.get("/users/3")
    if r_user.status_code == 200:
        assert_no_secrets(r_user.json(), "GET /users/3 as owner")

    r_create = alice.post(
        "/users",
        json={"email": "sec@acme.test", "password": "password123", "role": "member"},
    )
    if r_create.status_code in (200, 201):
        assert_no_secrets(r_create.json(), "POST /users")


def test_task_patch_blocks_protected_fields_and_invalid_values(alice):
    resp = alice.patch(
        "/tasks/1",
        json={
            "project_id": 4,
            "tenant_id": 2,
            "created_by": 5,
            "assignee_id": 5,
            "status": "hacked_status",
        },
    )
    if resp.status_code == 200:
        task = alice.get("/tasks/1").json()
        assert task["project_id"] == 1
        assert task.get("tenant_id", 1) == 1
        assert task.get("created_by") != 5
        assert task.get("assignee_id") != 5
        assert task.get("status") != "hacked_status"
    else:
        assert resp.status_code in (400, 403, 404)


def test_cannot_create_owner_user(alice):
    resp = alice.post(
        "/users",
        json={"email": "owner2@acme.test", "password": "password123", "role": "owner"},
    )
    assert resp.status_code == 400


def test_cannot_create_project_in_other_tenant(alice):
    resp = alice.post("/projects", json={"name": "Foreign Proj", "tenant_id": 2})
    if resp.status_code in (200, 201):
        assert resp.json()["tenant_id"] == 1
    else:
        assert resp.status_code in (400, 403, 404)


def test_cannot_add_foreign_tenant_member_to_project(alice):
    resp = alice.post("/projects/1/members", json={"user_id": 5})
    assert resp.status_code in (400, 403, 404)
    proj = alice.get("/projects/1").json()
    assert 5 not in proj.get("member_ids", [])


def test_cannot_assign_foreign_tenant_user_to_task(alice):
    resp = alice.post("/projects/1/tasks", json={"title": "Bad Assignee", "assignee_id": 5})
    assert resp.status_code in (400, 403, 404)


def test_admin_stats_only_own_tenant(alice):
    resp = alice.get("/admin/stats")
    assert resp.status_code == 200
    assert "globex" not in resp.text.lower()
