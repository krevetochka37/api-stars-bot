# Stars Payment Bot

Отдельный сервис для обработки платежей через Telegram Stars, который можно запускать как самостоятельный проект и подключать к любому вашему основному приложению.

### Что это такое

- Обрабатывает платежи через Telegram Stars (Invoice API).
- Поддерживает **несколько ботов одновременно** (по токенам в БД).
- Работает через **webhook** (FastAPI + Uvicorn).
- Отправляет уведомления о совершённых платежах в ваше основное приложение по HTTP.

---

## Требования

- Python 3.11+
- PostgreSQL
- Доступный снаружи HTTPS URL для webhook (в production)

---

## Установка как отдельного проекта

### Вариант 1. С использованием `uv` (рекомендуется)

1. Установите `uv` (если еще не установлен):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. В корне проекта установите зависимости и создайте виртуальное окружение:

```bash
uv sync
```

3. (Опционально) Активируйте виртуальное окружение:

```bash
source .venv/bin/activate  # Linux/macOS
# или
.venv\Scripts\activate     # Windows
```

4. Создайте файл окружения:

```bash
cp .env.example .env
```

5. Заполните все значения в `.env` под вашу инфраструктуру (см. раздел «Переменные окружения»).

---

### Вариант 2. С использованием `pip`

1. Установите зависимости в editable-режиме:

```bash
pip install -e .
```

2. Создайте и заполните файл окружения:

```bash
cp .env.example .env
```

3. Убедитесь, что в вашей базе данных есть активные токены ботов в таблице `stars_bot_tokens` с `is_active = TRUE` (см. вашу миграционную/ORM-схему).

---

## Запуск сервиса

### Development / локальный запуск

```bash
uvicorn app:app --host 0.0.0.0 --port 8003 --reload
```

или через `uv`:

```bash
uv run uvicorn app:app --host 0.0.0.0 --port 8003 --reload
```

Порт можно переопределить через переменную окружения `STARS_WEBHOOK_PORT` (по умолчанию `8003`).

### Production (webhook-сервер)

Запускаете Uvicorn/Gunicorn за reverse-proxy (nginx, caddy и т.п.) и пробрасываете HTTPS-домен на этот сервис. Пример простого запуска:

```bash
uvicorn app:app --host 0.0.0.0 --port 8003
```

URL, который Telegram будет дергать для webhook, указывается в `STARS_WEBHOOK_URL`.

---

## Структура проекта

```text
api-stars-bot/
├── app.py                 # Точка входа FastAPI (webhook-сервис)
├── stars_bot/
│   ├── handlers.py        # Обработчики апдейтов от Telegram
│   ├── services.py        # Бизнес-логика
│   ├── models.py          # Модели данных
│   ├── keyboards.py       # Клавиатуры
│   ├── transport.py       # Работа с Telegram API (invoice)
│   ├── notifications.py   # Уведомления в основное приложение
│   ├── utils.py           # Вспомогательные функции
│   ├── config/            # Конфигурация
│   ├── database/          # Работа с БД
│   └── ui/                # UI (переводы)
└── pyproject.toml         # Зависимости и метаданные проекта
```

---

## API эндпоинты сервиса

- `POST /stars/{token_id}` – основной webhook от Telegram для конкретного бота.
- `GET /` – базовая информация о сервисе.
- `GET /health` – health-check для мониторинга.
- `POST /setup-webhooks` – переустановка webhook'ов для всех активных ботов из БД.
- `POST /process-payment/{external_payment_id}` – ручная обработка платежа (требует admin-токен через заголовок `X-Admin-Token` или query-параметр `admin_token`).

---

## Переменные окружения

- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` – настройки подключения к PostgreSQL.
- `STARS_WEBHOOK_URL` – публичный HTTPS URL для webhook'ов (обязателен в production).
- `STARS_WEBHOOK_PORT` – порт локального сервера webhook (по умолчанию `8003`).
- `STARS_BOT_TOKEN` – токен тестового/основного Stars-бота (если используется фиксированный бот).
- `PROXY_USER`, `PROXY_PASS`, `PROXY_HOST`, `PROXY_PORT` – настройки прокси (опционально).
- `ENVIRONMENT` – окружение (`DEV`/`PROD`, по умолчанию `PROD`).
- `MAIN_APP_URL` – базовый URL вашего основного приложения для уведомлений о платежах (опционально, но нужен для интеграции).
- `ADMIN_TOKEN` – токен для защиты административных эндпоинтов (обязателен для `/process-payment/{external_payment_id}` и др.).

См. пример значений в `.env.example`.

---

## Зависимости (основные)

- `aiogram` – Telegram Bot API.
- `fastapi` – web-фреймворк.
- `uvicorn` – ASGI сервер.
- `asyncpg` – асинхронный драйвер PostgreSQL.
- `python-dotenv` – загрузка настроек из `.env`.
- `aiohttp` – HTTP-клиент для отправки уведомлений в основное приложение.

Точные версии и полный список см. в `pyproject.toml`.

---

## Интеграция с вашим основным приложением

После успешной оплаты сервис может отправлять уведомления в любое ваше приложение (например, основной бот/админку).

1. Укажите `MAIN_APP_URL` в `.env` файле (например, `https://your-main-app.com`).
2. В основном приложении реализуйте endpoint `/api/notify-payment-success`, который принимает `POST` запрос с JSON:

```json
{
  "user_id": 123456789,
  "amount": 500,
  "bot_id": "bot_token_hash",
  "payment_data": {
    "id": 1,
    "user_id": 123456789,
    "amount": 500,
    "status": "completed",
    "payment_provider": "stars",
    "bot_owner_id": 123,
    "bot_id": "bot_token_hash"
  }
}
```

3. Endpoint основного приложения должен возвращать JSON `{"success": true}` при успешной обработке уведомления.

Таким образом, этот репозиторий может использоваться как полностью отдельный сервис, который вы просто поднимаете рядом с вашим основным проектом и подключаете по HTTP.

Разработала Гасанова Марина
