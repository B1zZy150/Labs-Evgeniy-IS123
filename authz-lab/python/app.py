"""
Учебное API: управление проектами для нескольких организаций (тенантов).

ВНИМАНИЕ: приложение намеренно содержит уязвимости авторизации.
Запускать только локально. Не используйте этот код как образец.

Запуск:
    pip install -r requirements.txt
    python app.py            # http://127.0.0.1:8000
"""
import functools
import os
import secrets

from flask import Flask, g, jsonify, request

app = Flask(__name__)

ROLES = ("owner", "manager", "member", "guest")
STATUSES = ("todo", "in_progress", "done")

# --------------------------------------------------------------------------
# Хранилище в памяти
# --------------------------------------------------------------------------
TENANTS = {}
USERS = {}
PROJECTS = {}
TASKS = {}
COMMENTS = {}
TOKENS = {}  # token -> user_id
_ids = {}

POLICY_ATTR = "_policy"

ALLOWED_PROFILE_FIELDS = {"name", "bio"}
ALLOWED_USER_CREATE_FIELDS = {"email", "password", "name", "role"}
ALLOWED_NEW_USER_ROLES = {"manager", "member", "guest"}
ALLOWED_PROJECT_CREATE_FIELDS = {"name", "description"}
ALLOWED_PROJECT_UPDATE_FIELDS = {"name", "description"}
ALLOWED_MEMBER_FIELDS = {"user_id"}
ALLOWED_TASK_CREATE_FIELDS = {"title", "description", "assignee_id"}
ALLOWED_TASK_UPDATE_FIELDS = {"title", "description", "status", "assignee_id"}
ALLOWED_COMMENT_CREATE_FIELDS = {"text"}

def policy(*roles, public=False):
    """Явно задаёт политику доступа маршрута. Пустой список ролей означает «любая роль»."""
    def deco(fn):
        setattr(fn, POLICY_ATTR, {"roles": roles, "public": public})
        
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if public:
                return fn(*args, **kwargs)
            user = getattr(g, "user", None)
            if user is None:
                return error(401, "authentication required")
            if roles and user.get("role") not in roles:
                return error(403, "forbidden")
            return fn(*args, **kwargs)

        return wrapper
    return deco


def check_all_routes_have_policy(flask_app):
    missing = []
    for rule in flask_app.url_map.iter_rules():
        if rule.endpoint == "static":
            continue
        fn = flask_app.view_functions.get(rule.endpoint)
        if fn is None or not hasattr(fn, POLICY_ATTR):
            methods = sorted(rule.methods - {"HEAD", "OPTIONS"})
            missing.append(f"{methods} {rule.rule}")
    if missing:
        raise RuntimeError("маршруты без политики доступа: " + ", ".join(missing))
    
def next_id(kind):
    _ids[kind] = _ids.get(kind, 0) + 1
    return _ids[kind]


def seed():
    for d in (TENANTS, USERS, PROJECTS, TASKS, COMMENTS, TOKENS, _ids):
        d.clear()

    TENANTS.update({1: {"id": 1, "name": "Acme"}, 2: {"id": 2, "name": "Globex"}})

    def add_user(tenant_id, email, name, role, bio):
        uid = next_id("user")
        USERS[uid] = {
            "id": uid,
            "tenant_id": tenant_id,
            "email": email,
            "name": name,
            "role": role,
            "bio": bio,
            "is_active": True,
            "password": "password123",
            "api_key": "sk-" + email.split("@")[0] + "-" + str(uid * 7919),
        }

    # Acme: id 1..4
    add_user(1, "alice@acme.test", "Alice", "owner", "Основательница Acme")
    add_user(1, "bob@acme.test", "Bob", "manager", "Руководитель проектов")
    add_user(1, "carol@acme.test", "Carol", "member", "Дизайнер")
    add_user(1, "dave@acme.test", "Dave", "guest", "Внешний консультант")
    # Globex: id 5..8
    add_user(2, "erin@globex.test", "Erin", "owner", "Основательница Globex")
    add_user(2, "frank@globex.test", "Frank", "manager", "Менеджер")
    add_user(2, "grace@globex.test", "Grace", "member", "Разработчица")
    add_user(2, "heidi@globex.test", "Heidi", "guest", "Аудитор")

    def add_project(tenant_id, name, description, owner_id, member_ids):
        pid = next_id("project")
        PROJECTS[pid] = {
            "id": pid,
            "tenant_id": tenant_id,
            "name": name,
            "description": description,
            "owner_id": owner_id,
            "member_ids": list(member_ids),
        }

    add_project(1, "Website redesign", "Новый сайт компании", 2, [3, 4])
    add_project(1, "Internal audit", "Закрытый внутренний аудит", 1, [])
    add_project(2, "Mobile app", "Мобильное приложение Globex", 6, [7, 8])
    add_project(2, "Secret merger", "Конфиденциальная сделка", 5, [])

    def add_task(tenant_id, project_id, title, description, assignee_id, created_by):
        tid = next_id("task")
        TASKS[tid] = {
            "id": tid,
            "tenant_id": tenant_id,
            "project_id": project_id,
            "title": title,
            "description": description,
            "status": "todo",
            "assignee_id": assignee_id,
            "created_by": created_by,
        }

    add_task(1, 1, "Design homepage", "Макет главной страницы", 3, 2)
    add_task(1, 1, "Write copy", "Тексты для сайта", None, 2)
    add_task(1, 2, "Review expenses", "Проверить расходы за квартал", 2, 1)
    add_task(2, 3, "Build login screen", "Экран входа", 7, 6)
    add_task(2, 4, "Prepare term sheet", "Условия сделки", 6, 5)

    def add_comment(tenant_id, task_id, author_id, text):
        cid = next_id("comment")
        COMMENTS[cid] = {
            "id": cid,
            "tenant_id": tenant_id,
            "task_id": task_id,
            "author_id": author_id,
            "text": text,
        }

    add_comment(1, 1, 3, "Черновик готов")
    add_comment(1, 3, 2, "Нужны чеки")
    add_comment(2, 5, 5, "Строго конфиденциально")


seed()

# --------------------------------------------------------------------------
# Вспомогательные функции
# --------------------------------------------------------------------------


def error(status, message):
    return jsonify({"error": message}), status


@app.errorhandler(404)
def _not_found(_e):
    return error(404, "not found")


@app.errorhandler(405)
def _method_not_allowed(_e):
    return error(405, "method not allowed")


def json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def login_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return error(401, "authentication required")
        user = USERS.get(TOKENS.get(header[7:]))
        if user is None or not user["is_active"]:
            return error(401, "invalid token")
        g.user = user
        return fn(*args, **kwargs)

    return wrapper


def user_out(u):
    return {
        "id": u["id"],
        "tenant_id": u["tenant_id"],
        "name": u["name"],
        "email": u["email"],
        "role": u["role"],
        "bio": u["bio"],
        "is_active": u["is_active"],
    }


def can_see_project(user, project):
    if project["tenant_id"] != user["tenant_id"]:
        return False
    if user["role"] in ("owner", "manager"):
        return True
    return user["id"] in project["member_ids"]

class TenantRepo:
    """Единственный путь к данным из обработчиков. Тенант задан при создании."""

    def __init__(self, tenant_id):
        self._tenant_id = tenant_id

    def project(self, project_id):
        p = PROJECTS.get(project_id)
        return p if p and p["tenant_id"] == self._tenant_id else None

    def task(self, task_id):
        t = TASKS.get(task_id)
        return t if t and t["tenant_id"] == self._tenant_id else None

    def projects(self):
        return [p for p in PROJECTS.values() if p["tenant_id"] == self._tenant_id]

# в обработчике:  repo = TenantRepo(g.user["tenant_id"]);  repo.project(project_id)
# --------------------------------------------------------------------------
# Сервис отчётов (используется эндпоинтом /reports/...)
# --------------------------------------------------------------------------


def build_project_report(project_id,user):
    repo = TenantRepo(user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(user, project):
        return None
    tasks = [t for t in TASKS.values() if t["project_id"] == project_id]
    by_status = {s: 0 for s in STATUSES}
    assignees = set()
    for t in tasks:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
        if t["assignee_id"] in USERS:
            assignees.add(USERS[t["assignee_id"]]["name"])
    return {
        "project": project["name"],
        "description": project["description"],
        "tenant_id": project["tenant_id"],
        "task_count": len(tasks),
        "by_status": by_status,
        "assignees": sorted(assignees),
    }


# --------------------------------------------------------------------------
# Служебное (вне рамок аудита)
# --------------------------------------------------------------------------


@app.get("/healthz")
@policy(public=True)
def healthz():
    return jsonify({"status": "ok"})


@app.post("/_reset")
@policy(public=True)
def reset():
    """Сбрасывает данные к исходным. Нужен только для автотестов."""
    if os.environ.get("LAB_RESET") == "0":
        return error(404, "not found")
    seed()
    return jsonify({"status": "reset"})


# --------------------------------------------------------------------------
# Аутентификация и пользователи
# --------------------------------------------------------------------------


@app.post("/login")
@policy(public=True)
def login():
    data = json_body()
    if data is None:
        return error(400, "json object expected")
    for user in USERS.values():
        if user["email"] == data.get("email") and user["password"] == data.get("password"):
            token = secrets.token_hex(16)
            TOKENS[token] = user["id"]
            return jsonify({"token": token, "user": user_out(user)})
    return error(401, "invalid credentials")


@app.get("/users/me")
@login_required
@policy()
def get_me():
    return jsonify(user_out(g.user))


@app.patch("/users/me")
@login_required
@policy()
def update_me():
    data = json_body()
    if data is None:
        return error(400, "json object expected")
    extra = set(data) - ALLOWED_PROFILE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    for field in ALLOWED_PROFILE_FIELDS & set(data):
        g.user[field] = data[field]
    return jsonify(user_out(g.user)) 


@app.get("/users")
@login_required
@policy('owner', 'manager')
def list_users():
    users = [user_out(u) for u in USERS.values() if u["tenant_id"] == g.user["tenant_id"]]
    return jsonify(sorted(users, key=lambda u: u["id"]))


@app.get("/users/<int:user_id>")
@login_required
@policy()
def get_user(user_id):
    user = USERS.get(user_id)
    if user is None or user["tenant_id"] != g.user["tenant_id"]:
        return error(404, "not found")
    if g.user["role"] not in ("owner", "manager") and user["id"] != g.user["id"]:
        return error(404, "not found")
    return jsonify(user_out(user))


@app.post("/users")
@login_required
@policy('owner')
def create_user():
    data = json_body()
    if data is None:
        return error(400, "json object expected")
    extra = set(data) - ALLOWED_USER_CREATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    if not data.get("email") or not data.get("password"):
        return error(400, "email and password required")
    role = data.get("role", "member")
    if role not in ALLOWED_NEW_USER_ROLES:
        return error(400, "invalid role")
    uid = next_id("user")
    user = {
        "id": uid,
        "tenant_id": g.user["tenant_id"],
        "email": data["email"],
        "name": data.get("name", data["email"]),
        "role": data.get("role", "member"),
        "bio": "",
        "is_active": True,
        "password": data["password"],
        "api_key": "sk-" + secrets.token_hex(8),
    }
    USERS[uid] = user
    return jsonify(user_out(user)), 201


# --------------------------------------------------------------------------
# Проекты
# --------------------------------------------------------------------------


@app.get("/projects")
@login_required
@policy()
def list_projects():
    repo = TenantRepo(g.user["tenant_id"])
    projects = [p for p in repo.projects() if can_see_project(g.user, p)]
    return jsonify(sorted(projects, key=lambda p: p["id"]))


@app.post("/projects")
@login_required
@policy('owner', 'manager')
def create_project():
    data = json_body()
    if data is None or not data.get("name"):
        return error(400, "name required")
    extra = set(data) - ALLOWED_PROJECT_CREATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    pid = next_id("project")
    project = {
        "id": pid,
        "tenant_id":  g.user["tenant_id"],
        "name": data["name"],
        "description": data.get("description", ""),
        "owner_id": g.user["id"],
        "member_ids": [],
    }
    PROJECTS[pid] = project
    return jsonify(project), 201


@app.get("/projects/<int:project_id>")
@login_required
@policy()
def get_project(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    return jsonify(project)


@app.patch("/projects/<int:project_id>")
@login_required
@policy('owner', 'manager')
def update_project(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    data = json_body()
    if data is None:
        return error(400, "json object expected")
    extra = set(data) - ALLOWED_PROJECT_UPDATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    for field in ("name", "description"):
        if field in data:
            project[field] = data[field]
    return jsonify(project)


@app.put("/projects/<int:project_id>")
@login_required
@policy('owner', 'manager')
def replace_project(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    data = json_body()
    if data is None or "name" not in data:
        return error(400, "name required")
    extra = set(data) - ALLOWED_PROJECT_UPDATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    project["name"] = data["name"]
    project["description"] = data.get("description", "")
    return jsonify(project)


@app.delete("/projects/<int:project_id>")
@login_required
@policy("owner")
def delete_project(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    for tid in [t["id"] for t in TASKS.values() if t["project_id"] == project_id]:
        for cid in [c["id"] for c in COMMENTS.values() if c["task_id"] == tid]:
            del COMMENTS[cid]
        del TASKS[tid]
    del PROJECTS[project_id]
    return "", 204


@app.post("/projects/<int:project_id>/members")
@login_required
@policy('owner', 'manager')
def add_project_member(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    data = json_body()
    if data is None or data.get("user_id") not in USERS:
        return error(400, "valid user_id required")
    extra = set(data) - ALLOWED_MEMBER_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    
    target_id = data.get("user_id")
    target_user = USERS.get(target_id)
    if target_user is None or target_user["tenant_id"] != project["tenant_id"]:
        return error(400, "valid user_id required")
    
    if data["user_id"] not in project["member_ids"]:
        project["member_ids"].append(data["user_id"])
    return jsonify(project)


# --------------------------------------------------------------------------
# Задачи
# --------------------------------------------------------------------------


@app.get("/projects/<int:project_id>/tasks")
@login_required
@policy()
def list_tasks(project_id):
    
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    tasks = [t for t in TASKS.values() if t["project_id"] == project_id]
    return jsonify(sorted(tasks, key=lambda t: t["id"]))


@app.post("/projects/<int:project_id>/tasks")
@login_required
@policy('owner', 'manager', 'member')
def create_task(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    if g.user["role"] == "guest":
        return error(403, "forbidden")
    data = json_body()
    if data is None or not data.get("title"):
        return error(400, "title required")
    extra = set(data) - ALLOWED_TASK_CREATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    assignee_id = data.get("assignee_id")
    if assignee_id is not None:
        assignee = USERS.get(assignee_id)
        if assignee is None or assignee["tenant_id"] != g.user["tenant_id"]:
            return error(400, "invalid assignee")
    tid = next_id("task")
    task = {
        "id": tid,
        "tenant_id": project["tenant_id"],
        "project_id": project_id,
        "title": data["title"],
        "description": data.get("description", ""),
        "status": "todo",
        "assignee_id": assignee_id,
        "created_by": g.user["id"],
    }
    TASKS[tid] = task
    return jsonify(task), 201


@app.get("/tasks/<int:task_id>")
@login_required
@policy()
def get_task(task_id):
    repo = TenantRepo(g.user["tenant_id"])
    task = repo.task(task_id)
    if task is None:
        return error(404, "not found")
    project = repo.project(task["project_id"])
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    return jsonify(task)


@app.patch("/tasks/<int:task_id>")
@login_required
@policy('owner', 'manager', 'member')
def update_task(task_id):
    repo = TenantRepo(g.user["tenant_id"])
    task = repo.task(task_id)
    if task is None:
        return error(404, "not found")
    project = repo.project(task["project_id"])
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    if g.user["role"] == "guest":
        return error(403, "forbidden")
    if g.user["role"] == "member" and g.user["id"] not in (task["assignee_id"], task["created_by"]):
        return error(403, "forbidden")
    data = json_body()
    if data is None:
        return error(400, "json object expected")
    extra = set(data) - ALLOWED_TASK_UPDATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    if "status" in data and data["status"] not in STATUSES:
        return error(400, "invalid status")
    if "assignee_id" in data and data["assignee_id"] is not None:
        assignee = USERS.get(data["assignee_id"])
        if assignee is None or assignee["tenant_id"] != g.user["tenant_id"]:
            return error(400, "invalid assignee")
    for field in ALLOWED_TASK_UPDATE_FIELDS & set(data):
        task[field] = data[field]
    return jsonify(task)


# --------------------------------------------------------------------------
# Комментарии
# --------------------------------------------------------------------------


@app.get("/tasks/<int:task_id>/comments")
@login_required
@policy()
def list_comments(task_id):
    repo = TenantRepo(g.user["tenant_id"])
    task = repo.task(task_id)
    if task is None:
        return error(404, "not found")
    project = repo.project(task["project_id"])
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    comments = [c for c in COMMENTS.values() if c["task_id"] == task_id]
    return jsonify(sorted(comments, key=lambda c: c["id"]))


@app.post("/tasks/<int:task_id>/comments")
@login_required
@policy('owner', 'manager', 'member')
def create_comment(task_id):
    repo = TenantRepo(g.user["tenant_id"])
    task = repo.task(task_id)
    if task is None or task["tenant_id"] != g.user["tenant_id"]:
        return error(404, "not found")
    project = repo.project(task["project_id"])
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    if g.user["role"] == "guest":
        return error(403, "forbidden")
    data = json_body()
    if data is None or not data.get("text"):
        return error(400, "text required")
    extra = set(data) - ALLOWED_COMMENT_CREATE_FIELDS
    if extra:
        return error(400, f"unknown fields: {sorted(extra)}")
    cid = next_id("comment")
    comment = {
        "id": cid,
        "tenant_id": task["tenant_id"],
        "task_id": task_id,
        "author_id": g.user["id"],
        "text": data["text"],
    }
    COMMENTS[cid] = comment
    return jsonify(comment), 201


# --------------------------------------------------------------------------
# Отчёты и администрирование
# --------------------------------------------------------------------------


@app.get("/reports/project/<int:project_id>")
@login_required
@policy()
def project_report(project_id):
    repo = TenantRepo(g.user["tenant_id"])
    project = repo.project(project_id)
    if project is None or not can_see_project(g.user, project):
        return error(404, "not found")
    report = build_project_report(project_id,g.user)
    if report is None:
        return error(404, "not found")
    return jsonify(report)


@app.get("/admin/stats")
@login_required
@policy('owner')
def admin_stats():
    stats = []
    for tenant in TENANTS.values():
        tid = tenant["id"]
        if tid != g.user['tenant_id']:
            continue
        stats.append(
            {
                "tenant_id": tid,
                "name": tenant["name"],
                "users": sum(1 for u in USERS.values() if u["tenant_id"] == tid),
                "projects": sum(1 for p in PROJECTS.values() if p["tenant_id"] == tid),
                "tasks": sum(1 for t in TASKS.values() if t["tenant_id"] == tid),
            }
        )
    return jsonify(stats)


if __name__ == "__main__":
    check_all_routes_have_policy(app)
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), debug=False)
