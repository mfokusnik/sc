# Разработка SC

**Перед любой задачей прочитайте [AGENTS.md](AGENTS.md).** Экономия лимитов обязательна: не запускайте CI автоматически после каждого изменения.

Основная ветка: `main`. Фактическое состояние определяется кодом, миграциями и результатами CI, а не историческими заметками.

- Запуск и обновление: [README.md](README.md).
- Требования: [docs/PRODUCT.md](docs/PRODUCT.md); исходный контекст заказчика: [docs/HANDOFF.md](docs/HANDOFF.md).
- Архитектура: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- Эксплуатация и резервные копии: [docs/OPERATIONS.md](docs/OPERATIONS.md).
- Подготовка версии 1.0: [docs/RELEASE_1_0.md](docs/RELEASE_1_0.md). Не расширять объём до завершения проверок.
- Мобильный интерфейс и будущая Android-оболочка: [docs/MOBILE.md](docs/MOBILE.md).
- Первичная установка с восстановлением: [seed/README.md](seed/README.md).
- Чистая установка и правила стартовых справочников: [docs/STARTER_CATALOG.md](docs/STARTER_CATALOG.md).

Перед изменением бизнес-логики проверьте существующую реализацию и добавьте регрессионные тесты. Не изменяйте применённые миграции; при изменении схемы создайте новую. Проверки: `python -m pytest -q`, `cd frontend && npm test && npm run build`; интеграционные проверки Docker и браузера выполняет GitHub Actions. Не запускайте тесты на рабочей базе, не публикуйте реальные клиентские данные в логах и не удаляйте рабочий том.

## Экономный CI (обязательный порядок)

Откройте GitHub → Actions → Build and browser acceptance → Run workflow. В поле suite выберите только необходимое:

| Режим | Что проверяет |
| --- | --- |
| quick (по умолчанию) | Python compileall, встроенные Node.js тесты без установки зависимостей |
| backend | Полный серверный pytest и миграции чистой SQLite |
| frontend | Node.js тесты и полноценная сборка Vite, без Docker |
| navigation / personal-workspace / mobile-pocket / collaboration-sales / frontdesk / intake-suggestions / intake-settings / archive-dialog / wages / client-knowledge / import-analytics / price-navigation / settings / ui-smoke | Сборка frontend и только выбранный браузерный сценарий с отдельной SQLite |
| restore | Docker/PostgreSQL, первый запуск, большой синтетический импорт, поиск, резервная копия и изолированное восстановление |
| full | Все серверные, сборочные, интеграционные и браузерные проверки |

Прямой push в main не запускает runner; PR с изменениями кода запускает только quick. Документация сама по себе не запускает runner. Полный режим больше не запускается автоматически. Кэшируются загрузки pip и npm в соответствующих заданиях. Docker-кэш на GitHub пока не включён: его следует оценить отдельно с учётом квоты хранения; локальный Docker может повторно использовать слои. Для воспроизводимой сборки используйте npm ci из frontend.

При тестировании локально из корня проекта: `python -m compileall -q app migrations scripts tests`, `python -m pytest -q tests/test_НУЖНЫЙ.py`; из frontend: `npm test`, `npm run build`. Для браузерного сценария скопировать frontend/dist в app/ui, запустить нужный scripts/frontdesk_smoke.py с соответствующим аргументом или scripts/ui_smoke.py. Скрипты создают временную SQLite. Не запускайте на рабочем PostgreSQL.

Последний полный прогон до перехода на экономный режим: [47555348621](https://github.com/mfokusnik/sc/actions/runs/47555348621). Проверяйте его фактический результат, не запускайте новый полный CI только для проверки статуса. Изменённый workflow требует отдельной проверки при разрешённом ручном запуске.

## Ветка feature/refill-economics
Добавлены учёт заправок и расходников, единая ставка, ЛС и общие виды, автоматические шифрованные копии. См. [REFILL_ECONOMICS](docs/REFILL_ECONOMICS.md), [SHARING](docs/SHARING.md), [OPERATIONS](docs/OPERATIONS.md). Проверки навигации и распознавания внутренних ссылок выполнены локально на исходниках, сверенных с Git blob SHA (6 тестов, успешны). Остальные обязательные проверки перед слиянием: `pytest -q tests/test_refill_economics.py tests/test_staff_messages.py tests/test_backup_schedule.py tests/test_wages.py tests/test_wage_timing.py tests/test_personal_workspace.py tests/test_starter_catalog.py`, миграции 0022–0026 на SQLite и PostgreSQL, `npm ci && npm test && npm run build` в frontend, браузерные сценарии общих ссылок после входа, ЛС/шторок и настроек, реальный SMTP и восстановление зашифрованного дампа на тестовой БД. Полный CI не запускался.

## Доработка ЛС
Добавлены миграция 0027, двухпанельный чат, поиск, цитаты, переданные записи, черновики и подтверждение получателем. Локально выполнены четыре теста `frontend/tests/chat-model.test.js` на исходниках с совпадающими Git blob SHA; все четыре успешны. Полная сборка Vite, серверные тесты, миграции PostgreSQL и визуальная приёмка нового интерфейса не выполнены. Перед эксплуатацией проверить чаты под несколькими ролями, телефон, уход/возврат с черновиком, большое число непрочитанных, SMTP и восстановление. CI не запускался по правилу экономии. Слияние в main не является подтверждением готовности релиза.

Исправлена диагностика пустого списка ЛС после импорта: администратор видит неактивные записи, обычный сотрудник — только активных и прежних собеседников. Добавлен серверный регрессионный тест `test_disabled_staff_are_discoverable_only_to_staff_admin_or_previous_peer`; полный pytest и браузерный прогон не выполнены. Без изменения базы и миграций.
