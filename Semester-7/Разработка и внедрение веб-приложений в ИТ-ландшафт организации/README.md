# Разработка и внедрение веб-приложений в ИТ-ландшафт организации

Сидоров Дмитрий Сергеевич, ИТС-123. Учебный комплект, 7 семестр 2026/2027. Вариант 18: портал самообслуживания сотрудников заказчика и старая ITSM в аутсорсинговой компании.

## Состав

- `Материалы/` — семь исходных PDF: темы 1–5, задание и оформление курсовой.
- `Готовые работы/` — пять ответов на задания тем, три практические лабораторные, курсовая, текст защиты и презентация. Описательная часть в DOCX/PDF; Markdown оставлен как редактируемый источник новых отчётов.
- `code/` — учебный портал Node.js, генератор временного realm Keycloak, Dockerfile, Compose, Kubernetes, OpenAPI, мониторинг и проверки.
- `evidence/` — реальные результаты запусков и скриншоты. Секреты, cookies, OAuth-коды и kubeconfig отсутствуют.
- `Покрытие заданий.md` — связь требований и результатов.

Файлы подготовлены для проверки. Наличие комплекта не означает его отправку, принятие или выставление оценки.

## Что проверено

08.12.2026 выполнены 23 браузерные/API-проверки входа, ролей, объектного доступа и logout; 10 unit-тестов верификатора JWT; реальный выкат в kind, смена 0.1.0 на 0.2.0 и откат; получение метрик и переход PortalHighErrorRate в Firing. Доказательства находятся в `evidence/`.

Учебный код демонстрирует ограниченную часть проектной архитектуры. Промышленная ITSM, outbox/RabbitMQ, корпоративный AD и межорганизационная изоляция не развёрнуты. Затраты, нагрузка и экономический эффект курсовой — условные исходные данные модели. Сессии в памяти и JSON-хранилище ограничивают приложение одним процессом.

## Запуск

Нужны Node.js 22, Python 3, Docker и Compose. Docker runtime выбирается под свою среду. Из `code/`:

```sh
export LAB_RUNTIME_DIR="$(mktemp -d "$HOME/minor-lab.XXXXXX")"
python3 init_runtime.py
docker compose --env-file "$LAB_RUNTIME_DIR/env" up -d --build
node --test tests/*.test.mjs
node jwt-example.mjs
```

Портал: http://localhost:18081. Keycloak: http://localhost:18080. Prometheus: http://localhost:19090. Grafana: http://localhost:13000/d/minor-portal/.

LAB_RUNTIME_DIR должен быть вне репозитория и доступен Docker через общую папку. Учебные пользователи learner/other/admin и случайные пароли генерируются только во временном каталоге. При необходимости посмотреть их локально используйте `$LAB_RUNTIME_DIR/credentials.json`; не копируйте этот файл в репозиторий или отчёт. Повторный запуск `init_runtime.py` создаёт другие credentials и требует пересоздания учебного realm.

Браузерные проверки требуют Playwright с установленным Chromium. `tests/browser-check.mjs` читает `LAB_RUNTIME_DIR`, `tests/monitor-check.mjs` создаёт контролируемые 500 в течение 70 секунд. Эти маршруты предназначены для локального учебного стенда. Для headless Chrome можно задать CHROMIUM_EXECUTABLE. Реальные пароли, профиль основного браузера и внешние аккаунты не используются.

Остановка: `docker compose --env-file "$LAB_RUNTIME_DIR/env" down`. Данные учебных заявок остаются в отдельном Docker volume. Временный каталог с credentials можно удалить после остановки. Новый realm и новый клиент не смогут восстановить старую сессию.

## Kubernetes

```sh
kind create cluster --name minor-lab
docker build --build-arg APP_VERSION=0.1.0 -t minor-portal:0.1.0 .
kind load docker-image minor-portal:0.1.0 --name minor-lab
kubectl apply -f k8s/deploy.yaml
kubectl -n minor-lab rollout status deployment/portal
kubectl -n minor-lab port-forward svc/portal 18082:80
```

Для обновления соберите image 0.2.0 с APP_VERSION=0.2.0, загрузите в kind и измените одновременно image и label version в Deployment. Откат: `kubectl -n minor-lab rollout undo deployment/portal`, затем `rollout status` и проверка `/health`.

В kind проверялись health и управление версиями. OIDC и Grafana выполнялись в Compose. Kubernetes-манифест не содержит OIDC credentials и не обещает работающий SSO без дополнительной конфигурации.

## CI

`code/ci/github-actions.yml` — пример workflow. Он не подключён к корневому `.github/workflows` и не заявляется прошедшим удалённый CI. Локальные проверки фактически выполнены. Никаких commit/push или публикации сайта при подготовке комплекта не производится.
