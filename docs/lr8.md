# ЛР8. Заявки по статусу и наблюдение
GET /applications?status=accepted фильтрует доступные пользователю заявки. Без фильтра поведение сохранено. Неверный статус даёт 422. Перед выпуском на изолированной копии зафиксировать /version и ответы с двумя разными статусами. После выпуска повторить тем же участником и сравнить количество, права и время ответа. Проверка — tests/test_observation.py.

## Стенд
Использовать отдельный каталог на Linux, новый проект и свободные порты. Не останавливать БД ЛР2. В Bash выполнить

    make container-init
    export GRAFANA_PASSWORD=$(openssl rand -hex 32) HTTP_PORT=18088
    dc=(docker compose --env-file container.env -p cmobserve -f compose.yaml -f monitor/compose.yml)
    "${dc[@]}" build migrate
    "${dc[@]}" up -d --no-build --wait
    curl -fsSi http://127.0.0.1:18088/ready
    python3 scripts/smoke.py http://127.0.0.1:18088
    "${dc[@]}" exec -T prometheus promtool check config /etc/prometheus/prometheus.yml

Открыть Grafana через туннель 13000 на 127.0.0.1 гостевой ВМ, логин admin, пароль из защищённого окружения. Prometheus собирает данные каждой реплики напрямую. Счётчики относятся к одному процессу и сбрасываются при перезапуске. Частота запросов включает служебный трафик. Наблюдать панель минимум 2 минуты. Сравнить с состоянием после создания заявки.

## Учебный инцидент
Только для cmobserve. Записать время, health, ready, X-Request-ID, значения cm_ready и ALERTS до и после. Правило срабатывает после 30 секунд плохих данных с учётом интервала опроса.

    "${dc[@]}" stop db
    curl -i http://127.0.0.1:18088/health
    curl -i http://127.0.0.1:18088/ready
    "${dc[@]}" logs --since 2m app1 app2 | grep database_unavailable
    "${dc[@]}" ps -a db
    "${dc[@]}" start db
    python3 scripts/smoke.py http://127.0.0.1:18088

Ожидаются 200 и 503, событие об отказе БД и затем восстановление готовности. Если нет ответа upstream, проверить состояние контейнеров и журнал Nginx. Связать запись с запросом по X-Request-ID. Дополнительная проверка test_observation воспроизводит исключение SQL и восстановление, исключает попадание тестовой строки в журнал. Публичный /metrics должен дать 404. Завершить командой "${dc[@]}" down без удаления томов.
