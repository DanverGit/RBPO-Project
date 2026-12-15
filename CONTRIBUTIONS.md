# Вклад участников

Документы проекта составлялись и проверялись всей командой: M2 вёл итоговые редакции и реализацию, M1 и M3 участвовали в составлении документов и проверяли их согласованность с продуктом перед слиянием.

## M1

| Результат | Вклад | Проверяемый след |
| --- | --- | --- |
| Паспорт проекта | Составил первую версию паспорта: назначение, граница продукта, роли зрителя и сотрудника, сквозные сценарии 1–3, значимые данные | [PROJECT.md](PROJECT.md), commit [`e8d34e7`](https://github.com/DanverGit/RBPO-Project/commit/e8d34e7) |
| Первый набор SR | Сформулировал исходные требования SR-01–SR-08 с критериями приёмки; из них выросли текущие SR-01 (доступ к своим бронированиям), SR-02 (владелец из токена), SR-03 (административные операции) и SR-07 (сведения о привилегированной отмене) | [security-requirements.md](docs/security-requirements.md), commit [`1b1603d`](https://github.com/DanverGit/RBPO-Project/commit/1b1603d) |
| Проверка модели угроз и документов к EK1 | Участвовал в обсуждении и проверке модели угроз S03 и согласованных SR, T и D; проверил и принял изменения | PR [#1](https://github.com/DanverGit/RBPO-Project/pull/1) (слияние), ревью PR [#2](https://github.com/DanverGit/RBPO-Project/pull/2#pullrequestreview-5428014903) |

## M2

| Результат | Вклад | Проверяемый след |
| --- | --- | --- |
| Модель угроз T-01–T-10 и приоритетный набор | Построил модель продукта с границами доверия TB-1 и TB-2, описал угрозы и обосновал приоритетный набор T-01, T-03, T-04, T-05, T-06; доработал SR под угрозы | [threat-model.md](docs/threat-model.md), PR [#1](https://github.com/DanverGit/RBPO-Project/pull/1), commit [`27d52c9`](https://github.com/DanverGit/RBPO-Project/commit/27d52c9) |
| Проектные решения D-01–D-03 | Сформулировал решения и будущие проверки; в D-02 сравнил три варианта обеспечения уникальности места (уникальный индекс, `SERIALIZABLE`, блокировка сеанса + индекс); в D-03 разобрал контрпример с параллельными запросами, обходящими лимит, и уточнил по нему критерий SR-08 | [design-decisions.md](docs/design-decisions.md), commit [`edea8b5`](https://github.com/DanverGit/RBPO-Project/commit/edea8b5) |
| Минимальная техническая основа | Реализовал Web API с механизмами D-01–D-03, интеграционные тесты их проверок, окружение Docker Compose с PostgreSQL и Keycloak, smoke-проверку и инструкцию запуска | [`src/`](src/), [`tests/`](tests/), [`compose.yaml`](compose.yaml), [PROJECT.md, раздел 10](PROJECT.md#10-локальный-запуск), PR [#3](https://github.com/DanverGit/RBPO-Project/pull/3) |

## M3

| Результат | Вклад | Проверяемый след |
| --- | --- | --- |
| Составление и проверка документов к EK1 | Участвовал в составлении требований, модели угроз и проектных решений; проверил согласованность SR, T и D с паспортом и реализованным API перед слиянием | Ревью PR [#2](https://github.com/DanverGit/RBPO-Project/pull/2#pullrequestreview-5428006123) |

## ЭК3. Личный вклад по цепочкам

Команда работала совместно с сопоставимым объёмом участия. Для защиты общий результат распределён по направлениям. У каждого участника указаны проверяемое свойство и автоматизированная проверка. Ссылки показывают результат общей работы. Персональное распределение отражает разделение ответственности для защиты, авторов отдельных изменений можно проверить по истории Git.

| Участник | Подтверждение свойства | Автоматизированная проверка |
| --- | --- | --- |
| M1 · доступ | **T-01, T-03 → SR-01, SR-03 → D-01.** Сопоставление [критериев доступа M1](https://github.com/DanverGit/RBPO-Project/commit/1b1603d) с [проверкой владельца](tests/CinemaBooking.Tests/AuthorizationTests.cs#L20). Отказ 404 при чужой отмене сохраняет бронь и место. Владелец может отменить бронь. Вывод — [E-01, E-02](docs/evidence-index.md). | **Smoke с Keycloak.** [Сценарий смены пользователя и роли](scripts/smoke.py#L134) проверяет чужое чтение и различает анонимного клиента, зрителя и сотрудника на GET `/staff/bookings`. В [журнале стенда][stand] ожидаемая последовательность 401, 403, 200. [Подключение ветки к CI](https://github.com/DanverGit/RBPO-Project/commit/85fdaef). |
| M2 · лимиты | **T-06 → SR-08 → D-03.** Разбор [конкурентного обхода лимита](docs/design-decisions.md) и [проверка квоты](tests/CinemaBooking.Tests/BookingLimitTests.cs#L12). Из 12 запросов по месту проходят шесть, остальные получают 422. [E-05](docs/evidence-index.md) ограничивает вывод одной учётной записью. | **CI и запуск прокси.** [Перенос запуска ZAP в Python](https://github.com/DanverGit/RBPO-Project/commit/f2f048a) и [исправление порта](https://github.com/DanverGit/RBPO-Project/commit/2ebda7d). В [№2](https://github.com/DanverGit/RBPO-Project/actions/runs/49360246212) нет HTTP-ответа через прокси, в [№3][stand] получен 200 на `/health`. |
| M3 · целостность бронирования | **T-04, T-05 → SR-05, SR-04 → D-02.** Сверка [решения D-02](https://github.com/DanverGit/RBPO-Project/pull/2#pullrequestreview-5428006123) с [результатом конкурентного теста](tests/CinemaBooking.Tests/BookingConsistencyTests.cs#L15). На 20 запросов приходится один 201 и 19 ответов 409. Отдельная проверка БД фиксирует одну активную запись. Свидетельства — [E-03, E-04](docs/evidence-index.md), `integration.trx` в [отчётах тестов][source]. | **Охват DAST.** Сопоставление [повторного бронирования](scripts/smoke.py#L138) с [расчётом покрытия](scripts/passive_dast.py#L54) и [результатами стенда][stand]. Последовательный повтор даёт 409. В `dast-coverage.json` видны пропущенные операции сотрудника. Гонка с блокировкой места остаётся отдельным пробелом [G-06](docs/release-decision.md). |

[source]: https://github.com/DanverGit/RBPO-Project/actions/runs/49369853924/job/151939426074
[stand]: https://github.com/DanverGit/RBPO-Project/actions/runs/49369853924/job/151939426913
