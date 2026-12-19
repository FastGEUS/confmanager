# ЛР7. Подготовка Ubuntu Server 24.04
Только для новых ВМ с именами cm-training и cm-stage. В host_vars задать проверенные DNS-имена. Настроить SSH администратора с sudo и сверить ключи хостов по консоли. Контроллер Linux, ansible-core 2.18.6. Проверенный комплект устанавливается в отдельном venv командой pip install ansible==11.6.0 ansible-core==2.18.6. При установке только ядра добавить коллекции командой ansible-galaxy collection install -r infra/requirements.yml. Хранить разные файлы вне Git через ansible-vault create ~/training.vault и ~/staging.vault. Поля app_password, db_password, jwt_secret (по 64 символа hex), delivery_key (публичный ключ), registry_user, registry_token только для чтения, image_sha и image_digest. Не менять пароль существующего тома без ротации роли.

    export CM_ADMIN_IP=адрес_контроллера
    ansible-playbook -i infra/hosts.yml infra/site.yml --syntax-check
    ansible-playbook -i infra/hosts.yml infra/site.yml -l training -u admin -K --ask-vault-pass -e "@$HOME/training.vault"

Повторить, ожидать changed=0. На учебной ВМ выполнить sudo chmod 0600 /opt/cmstage/deploy/nginx.conf и повторить, проверить 0644 и curl -fsS http://127.0.0.1:18080/ready. Для staging заменить группу и vault. UFW разрешает только управляющий SSH, HTTP привязан к loopback. Не добавлять произвольные shell-команды, открытые порты или незашифрованные переменные. Проверить guard и согласование инфраструктуры до применения.
