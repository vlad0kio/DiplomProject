import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

_env_path = BASE_DIR / '.env'
if _env_path.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(_env_path)
    except ImportError:
        pass


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def _env_list(name, default=None):
    raw = os.environ.get(name, '')
    if not raw.strip():
        return list(default or [])
    return [item.strip() for item in raw.split(',') if item.strip()]


# --- Платформа ---

ON_RENDER = bool(os.environ.get('RENDER'))
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME', '')

# --- Базовые настройки ---

SECRET_KEY = os.environ.get(
    'SECRET_KEY',
    'django-insecure-dev-only-change-me-on-production',
)

DEBUG = _env_bool('DEBUG', True)

_allowed_hosts = _env_list(
    'ALLOWED_HOSTS',
    ['127.0.0.1', 'localhost'] if DEBUG else [],
)
if ON_RENDER:
    _allowed_hosts.extend(['.onrender.com'])
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in _allowed_hosts:
    _allowed_hosts.append(RENDER_EXTERNAL_HOSTNAME)
ALLOWED_HOSTS = list(dict.fromkeys(_allowed_hosts))

_csrf_origins = _env_list('CSRF_TRUSTED_ORIGINS', [])
if ON_RENDER and RENDER_EXTERNAL_HOSTNAME:
    _csrf_origins.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(_csrf_origins))

SITE_DISPLAY_NAME = os.environ.get(
    'SITE_DISPLAY_NAME',
    'Социальная сеть для любителей деревообработки',
)

YANDEX_MAPS_API_KEY = os.environ.get('YANDEX_MAPS_API_KEY', '')

# --- Приложения ---

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'posts',
    'friendships',
    'messaging',
    'core',
    'shop',
    'moderation',
    'events',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'messaging.middleware.GuestTokenMiddleware',
    'core.middleware.OnlineStatusMiddleware',
]

if ON_RENDER or _env_bool('USE_WHITENOISE', False):
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')

ROOT_URLCONF = 'woody.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.notifications_processor',
                'core.context_processors.site_name_processor',
            ],
        },
    },
]

WSGI_APPLICATION = 'woody.wsgi.application'

# --- База данных ---
# 1) DATABASE_URL — Render PostgreSQL (приоритет)
# 2) DB_NAME + DB_ENGINE — MySQL / PostgreSQL вручную
# 3) иначе SQLite

_database_url = os.environ.get('DATABASE_URL', '').strip()

if _database_url:
    import dj_database_url

    DATABASES = {
        'default': dj_database_url.config(
            default=_database_url,
            conn_max_age=600,
            ssl_require=_env_bool('DATABASE_SSL', ON_RENDER),
        )
    }
else:
    _db_name = os.environ.get('DB_NAME', '').strip()
    _db_engine = os.environ.get('DB_ENGINE', 'mysql').strip().lower()

    if _db_name:
        _db_common = {
            'NAME': _db_name,
            'USER': os.environ.get('DB_USER', ''),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', ''),
        }

        if _db_engine in ('postgresql', 'postgres', 'pgsql'):
            if not _db_common['PORT']:
                _db_common['PORT'] = '5432'
            DATABASES = {
                'default': {
                    'ENGINE': 'django.db.backends.postgresql',
                    **_db_common,
                }
            }
        else:
            if not _db_common['PORT']:
                _db_common['PORT'] = '3306'
            DATABASES = {
                'default': {
                    'ENGINE': 'django.db.backends.mysql',
                    'OPTIONS': {
                        'charset': 'utf8mb4',
                        'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
                    },
                    **_db_common,
                }
            }
    else:
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': BASE_DIR / 'db.sqlite3',
            }
        }

# --- Безопасность (продакшен) ---

SERVE_MEDIA = DEBUG or ON_RENDER

if not DEBUG:
    SESSION_COOKIE_SECURE = _env_bool('SESSION_COOKIE_SECURE', not ON_RENDER)
    CSRF_COOKIE_SECURE = _env_bool('CSRF_COOKIE_SECURE', not ON_RENDER)
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'

    if _env_bool('SECURE_SSL_REDIRECT', not ON_RENDER):
        SECURE_SSL_REDIRECT = True

    if _env_bool('USE_X_FORWARDED_HOST', True):
        USE_X_FORWARDED_HOST = True

    if _env_bool('USE_X_FORWARDED_PROTO', True):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# --- Пароли ---

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# --- Локализация ---

LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Moscow'
USE_I18N = True
USE_TZ = True

# --- Статика и медиа ---

STATIC_URL = '/static/'
STATICFILES_DIRS = []
STATIC_ROOT = BASE_DIR / 'staticfiles'

if ON_RENDER or _env_bool('USE_WHITENOISE', False):
    STORAGES = {
        'default': {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
        },
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
        },
    }

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- Авторизация ---

LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/feed/'
LOGOUT_REDIRECT_URL = '/accounts/login/'

# --- Почта ---

_email_host = os.environ.get('EMAIL_HOST', '').strip()
if _email_host:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = _email_host
    EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '587'))
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_TLS = _env_bool('EMAIL_USE_TLS', True)
    DEFAULT_FROM_EMAIL = os.environ.get(
        'DEFAULT_FROM_EMAIL',
        EMAIL_HOST_USER or 'noreply@example.com',
    )
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# --- Прочее ---

handler404 = 'core.views.custom_404_view'
