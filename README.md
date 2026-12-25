# ConfManager

Участники конференции подают заявки на доклады. Оргкомитет принимает решения, назначает взносы и отмечает оплату. Проект выполнен индивидуально по дисциплине «Методология и практики DevOps», тема 4 «Конференция».

**[История выпусков](https://github.com/FastGEUS/confmanager/releases) · [Проверки GitHub Actions](https://github.com/FastGEUS/confmanager/actions) · [Техническое задание](docs/TZ_ConfManager.md) · [HTTP API](docs/api.md)**

## Лабораторные работы

Версия приложения в этой ветке — **0.8.0**. Таблица связывает каждый этап с его инструкцией, задачей, запросом на слияние и проверкой. В ЛР8 также исправлен [порядок проверки готовности реплик](https://github.com/FastGEUS/confmanager/pull/26).

Теги в Git отмечают этапы разработки. В ранних сборках поле `version` оставалось равным `0.1.0`. Для точного сравнения двух развёрнутых сборок используйте поле `revision` ответа `/version` и digest образа.

| ЛР | Инструкция | Задача | Изменения | Что проверить |
|---|---|---|---|---|
| 1 | [Git и правила разработки](https://github.com/FastGEUS/confmanager/blob/main/docs/git-workflow.md) | [#1](https://github.com/FastGEUS/confmanager/issues/1) | [PR #2](https://github.com/FastGEUS/confmanager/pull/2) | Разрешение конфликта и тег [v0.1.0](https://github.com/FastGEUS/confmanager/tree/v0.1.0) |
| 2 | [Linux и PostgreSQL](https://github.com/FastGEUS/confmanager/blob/main/docs/lr2-deploy.md) | [#5](https://github.com/FastGEUS/confmanager/issues/5) | [PR #6](https://github.com/FastGEUS/confmanager/pull/6) | Две ВМ, systemd и [проверки после перезагрузки](docs/lr2-results.md) |
| 3 | [Тесты и миграции](https://github.com/FastGEUS/confmanager/blob/feature/lr3-verification/docs/lr3.md) | [#7](https://github.com/FastGEUS/confmanager/issues/7) | [PR #8](https://github.com/FastGEUS/confmanager/pull/8) | `make verify`, резервная копия и восстановление |
| 4 | [Docker Compose](https://github.com/FastGEUS/confmanager/blob/feature/lr4-containers/docs/lr4.md) | [#9](https://github.com/FastGEUS/confmanager/issues/9) | [PR #11](https://github.com/FastGEUS/confmanager/pull/11) | `make container-check`, две реплики за Nginx |
| 5 | [Непрерывная интеграция](https://github.com/FastGEUS/confmanager/blob/feature/lr5-ci/docs/lr5.md) | [#10](https://github.com/FastGEUS/confmanager/issues/10) | [PR #12](https://github.com/FastGEUS/confmanager/pull/12) | [Проверки CI](https://github.com/FastGEUS/confmanager/actions/runs/50600221663) и [согласование тестов](https://github.com/FastGEUS/confmanager/pull/21) |
| 6 | [Доставка и откат](https://github.com/FastGEUS/confmanager/blob/feature/lr6-delivery/docs/lr6.md) | [#14](https://github.com/FastGEUS/confmanager/issues/14) | [PR #15](https://github.com/FastGEUS/confmanager/pull/15) | [Два выпуска, проверка отказов и возврат версии](https://github.com/FastGEUS/confmanager/actions/runs/50629869243) |
| 7 | [Ansible](https://github.com/FastGEUS/confmanager/blob/feature/lr7-ansible/docs/lr7.md) | [#16](https://github.com/FastGEUS/confmanager/issues/16) | [PR #17](https://github.com/FastGEUS/confmanager/pull/17) | [Проверка playbook](https://github.com/FastGEUS/confmanager/actions/runs/50634420745) и [согласование ролей](https://github.com/FastGEUS/confmanager/pull/22) |
| 8 | [Наблюдаемость](https://github.com/FastGEUS/confmanager/blob/feature/lr8-observability/docs/lr8.md) | [#19](https://github.com/FastGEUS/confmanager/issues/19) | [PR #20](https://github.com/FastGEUS/confmanager/pull/20) | [Фильтр заявок, отказ БД и снятие тревог](https://github.com/FastGEUS/confmanager/actions/runs/50636200508) |

### Как проверить последнюю учебную версию

В отдельной копии на Linux с Python 3.12 и Make выполните команды ниже. Для тестов используется временная база SQLite.

```bash
git clone --branch release/0.8.0 https://github.com/FastGEUS/confmanager.git confmanager-lr8
cd confmanager-lr8
make setup
make verify
```

В [процессе CI](https://github.com/FastGEUS/confmanager/blob/feature/lr8-observability/.github/workflows/ci.yml) за проверки отвечает задание `verify`. Для демонстрации обязательного одобрения служит ветка `demo/lr5-acceptance`. Изменения тестов и инфраструктуры в PR #21 и #22 требуют независимого просмотра. Это правило действует на учебной ветке.

При проверке выпуска сравните `revision` в ответе `/version` с SHA коммита. Во время отказа БД `/health` показывает, что процесс работает, а `/ready` возвращает 503 до восстановления связи с PostgreSQL.

## Локальный запуск приложения

Python 3.11+, FastAPI, SQLAlchemy, Jinja2 и JavaScript. Для локального запуска используется SQLite, на двух серверах ЛР2 — PostgreSQL.

Из корня проекта:

```bash
python -m venv .venv
```

Linux/macOS: `source .venv/bin/activate`. Windows PowerShell: `.venv\Scripts\Activate.ps1`.

```bash
python -m pip install -r requirements.txt
python -m app.manage setup
python -m app.manage create-committee --email committee@example.org
python -m app.manage run
```

`setup` создаёт `.env` со случайным ключом JWT и таблицы БД. Существующая конфигурация и данные сохраняются. Пароль оргкомитета вводится скрыто, 12–128 символов. Команда не повышает права уже зарегистрированного участника.

- Интерфейс: <http://127.0.0.1:8000/>
- Документация API: <http://127.0.0.1:8000/docs>
- Служебные адреса: `/health`, `/ready`, `/version`

Настройки описаны в `.env.example`. Переменные окружения имеют приоритет над `.env`. Основные настройки: `DATABASE_URL`, `SECRET_KEY`, `APP_HOST`, `APP_PORT`, `ACCESS_TOKEN_EXPIRE_MINUTES`. Пример SECRET_KEY нужно заменить случайным ключом длиной не менее 32 байт; команда setup делает это автоматически. Для разработки можно запускать `python -m app.manage run --reload`.

## Функции и правила

Участник регистрируется, входит, подаёт тему и видит свои заявки. Оргкомитет видит все заявки, меняет их статусы, назначает оргвзнос и отмечает оплату. Права проверяются по БД; регистрация создаёт обычного участника.

Оплату можно отметить только для заявки accepted. Оплаченная заявка остаётся принятой, повторная отметка не меняет время оплаты. У одной заявки один взнос. Сумма положительная и содержит не более двух десятичных знаков. Это учёт оплаты, перевод денег приложением не выполняется.

Документы: [ТЗ](docs/TZ_ConfManager.md) ([Word](docs/TZ_ConfManager.docx)), [API](docs/api.md), [схема данных](docs/schema.md), [Git-процесс и конфликт](docs/git-workflow.md).

## ЛР2: Linux и PostgreSQL

Подготовка нового стенда из двух Ubuntu Server VM описана в [инструкции ЛР2](docs/lr2-deploy.md). В `deploy/` находятся служба systemd, пример окружения, создание БД и скрипт первоначальной установки. Развёртывание выполнено на двух VM; [результаты испытаний 6–8 октября 2026 года](docs/lr2-results.md) включают firewall, аварийный перезапуск, отказ и восстановление БД, изменение параметра systemd и reboot с сохранением заявки. Проверенная версия на стенде — `24cbe5c`; оформление отчёта и защита выполняются отдельно.

## Проверка перед сдачей и PR

```bash
python -m pip check
python -m compileall -q app
```

Затем проверить в интерфейсе и Swagger:

1. Зарегистрировать участника, войти и подать заявку. Без входа подача должна вернуть 401; второй участник не видит чужую заявку.
2. Войти оргкомитетом и назначить взнос. Оплата заявки new должна вернуть 400. Перевести заявку в accepted и отметить оплату — статус paid.
3. Повторная оплата сохраняет paid_at; перевод оплаченной заявки в rejected возвращает 400.
4. Проверить неверный email, пустую тему и отрицательную сумму — 422; неверный пароль — 401.
5. Перезапустить приложение: данные сохраняются. Проверить `/health`, `/ready` и `/version`.

`git check-ignore .env confmanager.db` должен показать оба файла; `git ls-files .env confmanager.db` ничего не выводит.

## Правила изменений на этапе ЛР1–2

Изменения проходят через GitHub issue → отдельную ветку → осмысленные коммиты → PR → просмотр diff → слияние. Перед PR обязательны команды и сценарии выше. При работе в одиночку проверка изменений самостоятельная и отмечается в PR.

Запрещено добавлять секреты и локальную БД, переписывать общую историю, вносить изменения в main в обход PR или убирать проверки ради прохождения ошибки. Первая версия обозначается тегом v0.1.0. На защите нужно показать Git-процесс, разрешённый конфликт и небольшое изменение через новый PR.

## ЛР3. Проверки, миграции и резервное копирование

В Linux из корня проекта выполните `make setup`, затем `make verify` и `make run`.
Для существующей базы сначала сделайте резервную копию. При настройке и запуске применяются миграции.
Команды для Windows и порядок восстановления приведены в [инструкции](docs/lr3.md).

К заявке можно приложить тезисы. Поле `abstract` в POST /applications необязательное.
Допускается от 1 до 3000 символов после удаления крайних пробелов. В старых заявках поле равно null.
Участник видит тезисы своих заявок, оргкомитет видит все заявки.
