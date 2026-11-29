# Инвентарь API


## Пользователи и аутентификация

```text
POST   /login          политика: публичный (без токена), при ошибке 401, без секретов | код: login | проверки: email/password, user_out -> ОК
GET    /users/me       политика: любая роль (нужен токен), без секретов | код: get_me | проверки: login_required, user_out -> ОК
PATCH  /users/me       политика: любая роль, менять только name и bio | код: update_me | проверки: login_required, user_out -> ОШИБКА: юзер может менять себе не только name и bio
GET    /users          политика: owner/manager, свой тенант, без секретов | код: list_users | проверки: tenant_id -> ОШИБКА: нет проверки роли; отдаёт сырых юзеров с секретами
GET    /users/{id}     политика: owner/manager — свой тенант, member/guest — только себя, иначе 404, без секретов | код: get_user | проверки: USERS.get -> ОШИБКА: нет проверки тенанта/роли; отдаёт сырого юзера с секретами
POST   /users          политика: только owner, свой тенант, допустимые роли manager/member/guest (owner нельзя -> 400), без секретов | код: create_user | проверки: наличие email и password, user_out -> ОШИБКА: нет проверки роли создателя (создать может любой); tenant_id и role берутся из тела запроса без ограничений
```

## Проекты

```text
GET    /projects                политика: любая роль, только видимые проекты своего тенанта | код: list_projects | проверки: can_see_project(g.user, p) -> ОК
POST   /projects                политика: owner/manager, тенант берётся из токена | код: create_project | проверки: роль owner/manager -> ОШИБКА: tenant_id берётся из тела запроса (data.get("tenant_id", g.user["tenant_id"])), можно создать проект в чужом тенанте
GET    /projects/{id}           политика: любая роль, если проект виден в своём тенанте, иначе 404 | код: get_project | проверки: tenant_id == g.user["tenant_id"] -> ОШИБКА: не проверяется участие для member и guest (can_see_project), закрытый проект своего тенанта виден всем пользователям этого тенанта
PATCH  /projects/{id}           политика: owner/manager, проект виден, менять только name и description | код: update_project | проверки: can_see_project, роль owner/manager, поля name и description -> ОК
PUT    /projects/{id}           политика: как PATCH (owner/manager, проект виден, name и description) | код: replace_project | проверки: tenant_id == g.user["tenant_id"] -> ОШИБКА: нет проверки видимости проекта (can_see_project) и роли (member и guest могут изменить проект)
DELETE /projects/{id}           политика: только owner (и проект виден) | код: delete_project | проверки: tenant_id == g.user["tenant_id"] -> ОШИБКА: нет проверки роли owner (любой пользователь тенанта может удалить проект с задачами и комментариями)
POST   /projects/{id}/members   политика: owner/manager, проект виден, user_id должен принадлежать тому же тенанту (иначе 400) | код: add_project_member | проверки: can_see_project, роль owner/manager, user_id in USERS -> ОШИБКА: не проверяется, что добавляемый user_id принадлежит тому же тенанту (можно добавить пользователя из другого тенанта)
```

## Задачи и комментарии

```text
GET    /projects/{id}/tasks     политика: любая роль, если проект виден, иначе 404 | код: list_tasks | проверки: can_see_project(g.user, project) -> ОК
POST   /projects/{id}/tasks     политика: owner/manager/member (проект виден), guest -> 403, исполнитель из того же тенанта | код: create_task | проверки: can_see_project, роль != guest, assignee в том же тенанте -> ОК
GET    /tasks/{id}              политика: любая роль, если проект задачи виден, иначе 404 | код: get_task | проверки: TASKS.get(task_id) -> ОШИБКА: нет проверки тенанта и видимости проекта задачи (любой пользователь видит любую задачу любого тенанта)
PATCH  /tasks/{id}              политика: проект виден; owner/manager — любые задачи, member — только где он исполнитель или автор, guest — 403; менять только title, description, status (todo/in_progress/done), assignee_id (свой тенант) | код: update_task | проверки: TASKS.get(task_id), task.update(data) -> ОШИБКА: нет проверки тенанта, видимости проекта и роли; можно менять project_id, tenant_id, created_by и др.; не проверяется допустимость status и принадлежность assignee_id своему тенанту
GET    /tasks/{id}/comments     политика: любая роль, если проект задачи виден, иначе 404 | код: list_comments | проверки: TASKS.get, can_see_project по project_id задачи -> ОК
POST   /tasks/{id}/comments     политика: owner/manager/member (если проект задачи виден), guest -> 403 | код: create_comment | проверки: task["tenant_id"] == g.user["tenant_id"] -> ОШИБКА: нет проверки видимости проекта (can_see_project) и запрета 403 для guest (guest и member не-участник закрытого проекта могут оставлять комментарии)
```

## Отчёты и администрирование

```text
GET    /reports/project/{id}    политика: как GET /projects/{id} (проект виден в своём тенанте), иначе 404 | код: project_report -> build_project_report | проверки: PROJECTS.get(project_id) внутри build_project_report -> ОШИБКА: нет проверки тенанта и видимости проекта (любой пользователь любого тенанта получает отчёт по любому проекту)
GET    /admin/stats             политика: только owner, статистика только своего тенанта | код: admin_stats | проверки: цикл по всем TENANTS.values() -> ОШИБКА: нет проверки роли owner (доступно всем ролям); возвращается статистика по всем тенантам системы
```