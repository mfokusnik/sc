# Фактическая проверка v0.4.2 — 2026-12-04

[GitHub Actions, run 47348395928](https://github.com/mfokusnik/sc/actions/runs/47348395928), коммит 2a200a40ba44ce98a87a9e45d40b19ea912960c5:
- Docker multi-stage React build, запуск Compose, PostgreSQL, /healthz, /api/branding и копирование app/ui: PASS (шаг Build and start actual Compose stack).
- Установка Python-зависимостей: PASS.
- Браузерная приёмка: BLOCKED до открытия приложения, Playwright 1.57.0 не поддерживает ubuntu26.04-x64, выбранную ubuntu-latest. Артефактов экранов нет.
- Очистка изолированного тестового стека: PASS.
- Runner в следующем коммите зафиксирован на ubuntu-24.04. Результат следующего запуска пока не известен.
- Не считать этот результат доказательством работы бизнес-транзакций PostgreSQL, визуального качества, совместимости с реальными мобильными устройствами или промышленной готовности. Lockfile не зафиксирован.

Локальные результаты предыдущей итерации: 16 pytest, 3 JS unit, HTTP smoke, синтаксис JSX. Здесь локальные тесты не повторялись, код продукта не менялся.

---

# Отчёт 0.4.0 — фактические проверки

- `python -m pytest -q`: 11 passed (5.54 s). Новые тесты клиентского реестра, истории, пагинации, прав и синтетического набора данных через API.
- `node --test frontend/tests/*.test.js`: 3 passed. `python -m compileall`: PASS. JSX parser: PASS, CSS PostCSS parse: PASS; это не проверка импортов и не bundling.
- `python scripts/http_smoke.py`: PASS, реальный HTTP на 9232, SQLite, миграции, логин, заявка, печать, скан, logout. HTML корня — legacy fallback, не React.
- `python scripts/print_visual.py docs/print-validation`: PASS после исправления разбиения сметы на две страницы. Реальные HTML-ответы /print получены через TestClient, переданы Chromium через set_content. QR загружен; квитанция и смета с двумя строками по одной странице A4; ширина 390px без горизонтального переполнения. Просмотрены смета desktop и квитанция mobile. Не физическая печать, не end-to-end browser navigation.
- `curl -I https://registry.npmjs.org/react`: ошибка DNS. `python scripts/ui_smoke.py`: остановился до запуска, нет app/ui/index.html. React build, зависимости, E2E, анимации, качество главного интерфейса, Docker/PostgreSQL — НЕ ПРОВЕРЕНЫ. Визуальный тест расширен, но не засчитывается заранее.
- Схема БД не изменена; не промышленный релиз.

---

# Отчёт 0.3.0

- pytest: 9 passed (4.62s), в том числе новый тест счётчиков, поисковых условий и прав закупщика.
- Node unit: 3 passed; JSX syntax (TS transpileModule, 6 файлов) PASS, не typecheck/bundling.
- HTTP smoke: PASS, реальный Uvicorn порт 9232, миграции, вход, заявка, QR, скан, logout; HTML — legacy fallback, НЕ новый интерфейс.
- Python compileall PASS.
- Chromium `set_content`: четыре статических дизайн-прототипа отрисованы; desktop 1440×900, mobile 390×844. Просмотрены desktop light/dark, исправлено вертикальное переполнение. Это не React, не E2E, не проверка интерактивности.
- npm registry DNS unavailable (`curl` Could not resolve host), lockfile/сборка/реальный React E2E NOT RUN. Обновлён Playwright smoke, не засчитывать до выполнения. Docker/PostgreSQL/реальные устройства NOT RUN.
- Изменения схемы отсутствуют. До промышленной эксплуатации — прежние ограничения.

---

# Отчёт проверок 0.2.0

Дата 2026-12-04. Тестирование на синтетических данных, Python 3.13.5 / Node 22.16.0. База SQLite. Прежняя схема сохранена.

| Проверка | Фактический результат |
|---|---|
| `python -m pytest -q` | PASS, 8 passed (последний запуск 3.40 s) |
| `python scripts/http_smoke.py` | PASS, порт 9232, реальный HTTP, legacy HTML/JS, auth, приём, QR, скан, logout |
| `node --test frontend/tests/*.test.js` | PASS, 3 tests (деньги, метаданные, CSRF и обработка 409) |
| TypeScript transpileModule с JSX ReactJSX для 6 файлов frontend/src | PASS, синтаксическая трансляция; НЕ проверка типов, НЕ bundling, НЕ проверка импортов из npm |
| `node --check frontend/vite.config.js`, `python -m compileall -q app scripts tests migrations` | PASS |
| npm view / npm install --offline | BLOCKED, EAI_AGAIN registry.npmjs.org / ENOTCACHED; пакетов нет |
| `npm run build`, lockfile, audit | NOT RUN, нет npm dependencies |
| `python scripts/ui_smoke.py` | BLOCKED до запуска, отсутствует app/ui/index.html; браузерная проверка не выполнена |
| CI, Docker build / PostgreSQL, реальные устройства | NOT RUN |

Новый UI не был визуально проверен. Результаты серверных тестов не подтверждают работоспособность React или качество его внешнего вида. Legacy fallback не является новым интерфейсом. Нужен запуск на сетевой среде и проверка всей цепочки, включая desktop/mobile и CSP. В CI включён новый сценарий, но выполнение CI не подтверждено.

---

Исторический отчёт 0.1.0 (ниже):

# Отчёт проверок 0.1.0

Дата: 2026-12-04. Среда: Python 3.13.5, Node 22.16.0, SQLite; установленные FastAPI 0.128.2, SQLAlchemy 2.0.50, Alembic 1.18.4, Pydantic 2.13.5, Uvicorn 0.48.0. Все проверенные данные синтетические, временные базы вне репозитория.

| Проверка | Результат |
|---|---|
| `python -m pytest -q` | PASS: 8 passed (повторный запуск 3.70s) |
| `python scripts/http_smoke.py` | PASS: реальный Uvicorn, порт 9232, миграция, bootstrap, HTML/JS, вход, создание заявки, QR-печать, загрузка скана, выход |
| `node --check app/static/app.js` | PASS: синтаксис JS |
| `python -m compileall -q app migrations scripts tests` | PASS: синтаксис Python |
| `alembic upgrade head` на новой SQLite + `alembic check` | PASS: No new upgrade operations detected |
| `python scripts/browser_smoke.py` | BLOCKED: Chromium стартовал, но навигация на локальный URL запрещена политикой среды: `net::ERR_BLOCKED_BY_ADMINISTRATOR`. До первого экрана не дошли. Сценарий не засчитывается как пройденный. |
| Docker build / Compose / PostgreSQL 17 | NOT RUN: Docker и psycopg не установлены в доступной среде, контейнерное развёртывание и совместимость зависимостей при чистой сетевой установке не проверены |
| Реальная печать, телефон, QR-сканирование, TLS, нагрузка | NOT RUN |

## Проверенное pytest

1. Логин/выход, отсутствие доступа без сессии, CSRF и origin, ограничение закупщика, запрет коммерческих правил инженеру.
2. Приём, поиск клиента/заявки, квитанция, QR HTML, цена диагностики из настройки, валидация.
3. Прайс по алиасу, ограничение себестоимости, снапшот цены, скидка, запрет повторного применения, версия сметы, устаревшая версия.
4. Недопустимые переходы статуса, stale version, запрет добавления строк закрытого заказа.
5. Закупка: запрос, согласование директором, покупка с ценой, оплата, доставка, права.
6. Скан: проверка формата, отказ в привязке к чужой заявке, сохранение оригинальных байтов, запрет доступа, версия документа после обновления организации.
7. WebSocket: авторизованное соединение, событие изменения после записи.
8. Сроки/категории/пороги коммерческих правил, нормализация телефона.

Тесты проверяют backend через TestClient, кроме отдельного реального HTTP smoke. Они не являются доказательством корректности всего интерфейса или промышленной безопасности. Конкуренция проверялась последовательной попыткой записи старой версии, а не параллельными транзакциями в PostgreSQL. Браузерный сценарий написан как проверка: вход → приём → диагностика → работа → печать/PDF → закупка → мобильная роль → скан → история; нужен повторный запуск и исправления. Не обходить ограничения политики среды.
