# HW2 в Kubernetes

Исходник: `service/` — приложение на Python и PostgreSQL.

## Архитектура

- `ds-hw2` Deployment — приложение и веб-сервер в одном контейнере
  (два процесса через `docker-entrypoint.sh`).
- `postgres` Deployment + Service — отдельная база, приложение ходит на
  `postgres:5432`.
- `postgres-schema` ConfigMap — схема БД; PostgreSQL применяет её при первом
  старте пустого каталога данных.

SQLite-версия остаётся в истории git (коммит `52cd51c`); текущая ветка
переведена на PostgreSQL.

## Настройки

Приложение читает переменные окружения:

| Переменная | По умолчанию | В контейнере |
|---|---|---|
| `WEB_HOST` | `127.0.0.1` | `0.0.0.0` |
| `WEB_PORT` | `38080` | `38080` |
| `APP_HOST` | `127.0.0.1` | `127.0.0.1` |
| `APP_PORT` | `38081` | `38081` |
| `DB_HOST` | `127.0.0.1` | `postgres` |
| `DB_PORT` | `5432` | `5432` |
| `DB_USER` | `student` | `student` |
| `DB_NAME` | `student` | `student` |
| `DB_PASSWORD` | пусто | пусто |

В кластере используется `POSTGRES_HOST_AUTH_METHOD=trust`: это учебный
namespace, а `postgres` — ClusterIP, не выходящий наружу. Для реального
развёртывания нужен пароль и Secret.

Если меняешь `WEB_PORT`, обнови `containerPort` в `deployment.yaml`;
`EXPOSE` в `Dockerfile` — только документация.

## Сборка

```sh
cd service
docker build --build-arg GIT_COMMIT="$(git rev-parse --short HEAD)" \
  -t nasa1424/ds-hw2:pg .
```

`pg8000` ставится из `requirements.txt`; `WEB_HOST=0.0.0.0` уже задан в
`Dockerfile`.

Локальная проверка с PostgreSQL в Docker:

```sh
docker network create ds-hw2-test

docker run -d --name ds-hw2-pg --network ds-hw2-test \
  -e POSTGRES_USER=student -e POSTGRES_DB=student \
  -e POSTGRES_HOST_AUTH_METHOD=trust \
  -v "$PWD/schema.sql:/docker-entrypoint-initdb.d/01-schema.sql:ro" \
  postgres:16-alpine

docker run -d --name ds-hw2-app --network ds-hw2-test -p 28080:38080 \
  -e DB_HOST=ds-hw2-pg -e DB_PORT=5432 \
  -e DB_USER=student -e DB_NAME=student \
  nasa1424/ds-hw2:pg

curl -sS -X POST http://127.0.0.1:28080/increment \
  -H 'Content-Type: application/json' -d '{"number":5}'
```

Ожидаемо: `{"result":6}`; повтор `5` — `409 DUPLICATE_NUMBER`;
`4` — `409 PREDECESSOR_OF_PROCESSED`; `6` — `{"result":7}`.

## Push

Образ `nasa1424/ds-hw2:pg` запушен в Docker Hub:

```
nasa1424/ds-hw2:pg
sha256:f6aa30b3832ca5c9f03d097583ebde549252bd5efdb01c1fc35b195f01575b12
```

`deployment.yaml` закреплён на этом digest. После пересборки образа обнови
digest в манифесте.

## Kubernetes

Порядок применения:

```sh
kubectl apply -f k8s/postgres.yaml
kubectl -n student-19 rollout status deploy/postgres

kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
kubectl -n student-19 rollout status deploy/ds-hw2
```

Проверка:

```sh
kubectl -n student-19 get deploy,svc,pods -o wide
kubectl -n student-19 exec deploy/postgres -- \
  psql -U student -d student -c '\dt'
```

Внешний адрес приложения — IP node-19, порт 80:

```text
http://172.16.2.58
```

```sh
curl -sS -X POST http://172.16.2.58/increment \
  -H 'Content-Type: application/json' -d '{"number":5}'
# {"result":6}
```

`Service` приложения имеет `externalIPs: [172.16.2.58]`; kube-proxy на
node-19 принимает порт 80 и DNAT-ит его на под. IP мастера
`172.16.2.88:80` с VPN недоступен, поэтому используется адрес node-19.

Проверка через port-forward (если внешний адрес не нужен):

```sh
kubectl -n student-19 port-forward svc/ds-hw2 18080:80
# в другом терминале:
curl -sS -X POST http://127.0.0.1:18080/increment \
  -H 'Content-Type: application/json' -d '{"number":5}'
```

## Ingress

`k8s/ingress.yaml` — черновик. В кластере уже есть класс `traefik`, но
преподаватель должен выдать host/класс для сдачи. В файле сейчас заглушки
`nginx` и `hw2.student-19.local`; после уточнения заменить и применить.

## Ограничения

- PostgreSQL использует `emptyDir`: история переживает перезапуск контейнера
  в том же Pod, но теряется при пересоздании Pod. Для сохранности нужен
  StatefulSet/PVC или managed PostgreSQL.
- `POSTGRES_HOST_AUTH_METHOD=trust` — только для лабораторной среды.
- Один экземпляр PostgreSQL без репликации. Для нескольких app-реплик
  `processing_guard` сериализует запросы; для HA нужна репликация/ failover.
- `processing_guard` берётся `SELECT ... FOR UPDATE` с `lock_timeout = '3s'`;
  при долгом ожидании запрос вернёт `503`.
- Схема применяется только при пустом каталоге данных. Изменения схемы
  требуют отдельной миграции.
- `deployment.yaml` закреплён на digest `nasa1424/ds-hw2:pg`. После
  пересборки образа обнови digest в манифесте.
