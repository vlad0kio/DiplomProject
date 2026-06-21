#!/bin/bash
# Простой деплой на VPS (запускать из корня проекта woody).
set -e

python -m pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput

echo "Готово. Перезапустите gunicorn:"
echo "  gunicorn -c gunicorn.conf.py woody.wsgi:application"
