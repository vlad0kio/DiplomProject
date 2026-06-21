# Render по умолчанию запускает: gunicorn app:app
# Этот файл перенаправляет на Django WSGI.
from woody.wsgi import application

app = application
