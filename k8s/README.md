# HW2 в Kubernetes

Исходник: `service/` (SQLite-версия из `ds_homework`).

## Настройки

Адрес и порты задаются переменными окружения:

| Переменная | По умолчанию | В контейнере |
|---|---|---|
| `WEB_HOST` | `127.0.0.1` | `0.0.0.0` |
| `WEB_PORT` | `38080` | `38080` |
| `APP_HOST` | `127.0.0.1` | `127.0.0.1` |
| `APP_PORT` | `38081` | `38081` |

`webserver.py` и `application.py` читают их при старте. Локальный запуск без
переменных сохраняет прежнее поведение: оба процесса слушают `127.0.0.1`.
Если меняешь `WEB_PORT`, обнови `containerPort` в `deployment.yaml`;
`EXPOSE` в `Dockerfile` — только документация.

## Сборка

```sh
cd service
docker build --build-arg GIT_COMMIT="$(git rev-parse --short HEAD)" \
  -t nasa1424/ds-hw2:env-bind .
```

`WEB_HOST=0.0.0.0` уже задан в `Dockerfile`, поэтому контейнер доступен
снаружи без правки исходника.

Локальная проверка без Kubernetes:

```sh
docker run --rm -p 28080:38080 nasa1424/ds-hw2:env-bind
curl -sS -X POST http://127.0.0.1:28080/increment \
  -H 'Content-Type: application/json' -d '{"number":5}'
```

Ожидаемо: `{"result":6}`; повтор `5` — `409 DUPLICATE_NUMBER`;
`4` — `409 PREDECESSOR_OF_PROCESSED`; `6` — `{"result":7}`.

## Push

Ранее в Docker Hub был запушен образ:

```
nasa1424/ds-hw2:1568ad0
sha256:7052414f53d00a9c4ba133147b37ca038e049cbf58d7e7a5e1d1addcf9c50ee1
```

Он собран до появления `WEB_HOST` и использует старую правку через `sed`.
После изменения `webserver.py` нужно собрать и запушить новый тег, например
`nasa1424/ds-hw2:env-bind`, и обновить `image:` в `deployment.yaml`.

## Kubernetes

Развёрнуто в `student-19`. Внешний адрес — IP node-19, порт 80:

```text
http://172.16.2.58
```

Проверка:

```sh
curl -sS -X POST http://172.16.2.58/increment \
  -H 'Content-Type: application/json' -d '{"number":5}'
# {"result":6}
```

Состояние:

```sh
kubectl -n student-19 get deploy,svc,pods -o wide
```

`Service` имеет `externalIPs: [172.16.2.58]`; kube-proxy на node-19 принимает
порт 80 и DNAT-ит его на под. IP мастера `172.16.2.88:80` с VPN недоступен,
поэтому используется адрес node-19.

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

- SQLite: история в `/data/history.db`, том `emptyDir` — при пересоздании пода
  история теряется. Для сохранения нужен PVC (в кластере пока нет StorageClass).
  Сбросить историю: `kubectl -n student-19 delete pod -l app=ds-hw2`.
- Один реплика и стратегия `Recreate`: несколько реплик с SQLite дадут разные
  истории и несогласованные ответы.
- `deployment.yaml` сейчас ссылается на старый образ `1568ad0`. Пока новый
  образ не собран и не запушен, переменные `WEB_*`/`APP_*` в манифесте
  задаются, но старый образ их не читает; он всё ещё работает благодаря
  прежней `sed`-правке.
