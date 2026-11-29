# Матрица прав доступа
```csv
persona,роль,метод,путь,объект,ожидается
alice,owner,DELETE,/projects/1,свой тенант,204
bob,manager,DELETE,/projects/1,свой тенант,403
carol,member,DELETE,/projects/1,участник проекта 1,403
dave,guest,DELETE,/projects/1,участник проекта 1,403
erin,owner,DELETE,/projects/1,другой тенант,404
frank,manager,DELETE,/projects/1,другой тенант,404
grace,member,DELETE,/projects/1,другой тенант,404
heidi,guest,DELETE,/projects/1,другой тенант,404
anon,-,DELETE,/projects/1,-,401

alice,owner,GET,/projects/2,свой тенант (закрытый),200
bob,manager,GET,/projects/2,свой тенант (закрытый),200
carol,member,GET,/projects/2,свой тенант (не участник),404
dave,guest,GET,/projects/2,свой тенант (не участник),404
erin,owner,GET,/projects/2,другой тенант,404
anon,-,GET,/projects/2,-,401

alice,owner,PUT,/projects/1,свой тенант,200
bob,manager,PUT,/projects/1,свой тенант,200
carol,member,PUT,/projects/1,участник проекта 1,403
dave,guest,PUT,/projects/1,участник проекта 1,403
erin,owner,PUT,/projects/1,другой тенант,404
anon,-,PUT,/projects/1,-,401

alice,owner,GET,/users,свой тенант,200
bob,manager,GET,/users,свой тенант,200
carol,member,GET,/users,свой тенант,403
dave,guest,GET,/users,свой тенант,403
anon,-,GET,/users,-,401

alice,owner,GET,/users/3,юзер своего тенанта,200
bob,manager,GET,/users/3,юзер своего тенанта,200
carol,member,GET,/users/3,свой профиль,200
carol,member,GET,/users/1,другой юзер своего тенанта,404
dave,guest,GET,/users/4,свой профиль,200
dave,guest,GET,/users/1,другой юзер своего тенанта,404
erin,owner,GET,/users/1,другой тенант,404

alice,owner,POST,/users,свой тенант (Acme),201
erin,owner,POST,/users,свой тенант (Globex),201
bob,manager,POST,/users,свой тенант,403
carol,member,POST,/users,свой тенант,403
dave,guest,POST,/users,свой тенант,403
anon,-,POST,/users,-,401

alice,owner,PATCH,/tasks/1,задача проекта 1,200
bob,manager,PATCH,/tasks/1,задача проекта 1 (автор),200
carol,member,PATCH,/tasks/1,задача проекта 1 (исполнитель),200
carol,member,PATCH,/tasks/2,задача проекта 1 (не автор и не исполнитель),403
dave,guest,PATCH,/tasks/1,задача проекта 1 (участник проекта),403
erin,owner,PATCH,/tasks/1,другой тенант,404

alice,owner,POST,/tasks/1/comments,задача проекта 1,201
bob,manager,POST,/tasks/1/comments,задача проекта 1,201
carol,member,POST,/tasks/1/comments,задача проекта 1,201
dave,guest,POST,/tasks/1/comments,задача проекта 1,403
carol,member,POST,/tasks/3/comments,задача закрытого проекта 2,404
erin,owner,POST,/tasks/1/comments,другой тенант,404

alice,owner,GET,/reports/project/2,закрытый проект 2,200
bob,manager,GET,/reports/project/2,закрытый проект 2,200
carol,member,GET,/reports/project/2,не участник проекта 2,404
erin,owner,GET,/reports/project/2,другой тенант,404

alice,owner,GET,/admin/stats,свой тенант (Acme),200
erin,owner,GET,/admin/stats,свой тенант (Globex),200
bob,manager,GET,/admin/stats,свой тенант,403
carol,member,GET,/admin/stats,свой тенант,403
dave,guest,GET,/admin/stats,свой тенант,403
anon,-,GET,/admin/stats,-,401