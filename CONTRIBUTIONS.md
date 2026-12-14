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

| Участник | Подтверждение свойства или исправление | Автоматизированная проверка |
| --- | --- | --- |
| M1 | Сформулировал критерии доступа [SR-01 и SR-03](https://github.com/DanverGit/RBPO-Project/commit/1b1603d) и проверил их согласованность в [ревью](https://github.com/DanverGit/RBPO-Project/pull/2#pullrequestreview-5428014903). Сопоставление требуемых отказов с E-01 и E-02 приведено в [G-01](docs/release-decision.md). | В истории DanverGit — [подключение текущей ветки к CI](https://github.com/DanverGit/RBPO-Project/commit/85fdaef). Изменение и сверку G-01 подготовил Codex по заданию пользователя. Личное ревью M1 этих результатов пока не зафиксировано. |
| M2 | Реализовал и проверил SR-08 в [тестах квоты](https://github.com/DanverGit/RBPO-Project/commit/795e28a). [E-05](docs/evidence-index.md) связывает параллельные запросы с состоянием БД и границей защиты T-06. | [Перенёс запуск ZAP в Python](https://github.com/DanverGit/RBPO-Project/commit/f2f048a), [разделил порты прокси и API](https://github.com/DanverGit/RBPO-Project/commit/2ebda7d). Результат виден при сравнении [№2](https://github.com/DanverGit/RBPO-Project/actions/runs/49360246212) и [№3](https://github.com/DanverGit/RBPO-Project/actions/runs/49369853924). |
| M3 | [Ревью PR №2](https://github.com/DanverGit/RBPO-Project/pull/2#pullrequestreview-5428006123) подтверждает участие в согласовании проектных решений. Персональный вывод M3 по результатам [E-03 и E-04](docs/evidence-index.md) в материалах ЭК3 отсутствует. | [Тесты согласованности](tests/CinemaBooking.Tests/BookingConsistencyTests.cs) и [отчёт CI](https://github.com/DanverGit/RBPO-Project/actions/runs/49369853924) доступны команде. Личный запуск, изменение или ревью автоматизированной проверки со стороны M3 не подтверждены. |

Для подтверждения личного вклада M1 и M3 нужны ссылки на выполненную ими работу с конкретным наблюдением по свойству и по автоматической проверке. Авторство общего отчёта CI участникам не приписывается.
