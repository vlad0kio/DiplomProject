#!/bin/bash
# Создание БД на Beget делается в панели «MySQL», не этим скриптом.
# На сервере после загрузки проекта:
#   cd ~/woody && bash deploy/setup_beget.sh

set -e
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "Нет файла .env — скопируйте .env.example"
  exit 1
fi

python3 -m venv venv 2>/dev/null || true
. venv/bin/activate

pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput

echo ""
echo "Готово. Создайте админа: python manage.py createsuperuser"
echo "Запуск: gunicorn -c gunicorn.conf.py woody.wsgi:application"
