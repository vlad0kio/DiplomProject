# Запуск на сервере:
#   gunicorn -c gunicorn.conf.py woody.wsgi:application

bind = '127.0.0.1:8000'
workers = 2
timeout = 120
accesslog = '-'
errorlog = '-'
