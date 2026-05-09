# ══════════════════════════════════════════════
#  траваVPN — Конфигурация
#  Все значения берутся из переменных окружения Railway
# ══════════════════════════════════════════════

import os

# ── Telegram ──────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "ВАШ_ТОКЕН")
ADMIN_ID   = int(os.getenv("ADMIN_ID", "123456789"))
MINI_APP_URL = os.getenv("MINI_APP_URL", "https://your-app.netlify.app")

# ── Сервер Aeza ───────────────────────────────
SERVER_HOST = os.getenv("SERVER_HOST", "127.0.0.1")

# ── x-ui / 3x-ui ─────────────────────────────
# Адрес панели, например: http://1.2.3.4:54321 (без слеша в конце)
XUI_HOST       = os.getenv("XUI_HOST", "http://127.0.0.1:54321")
XUI_USER       = os.getenv("XUI_USER", "admin")
XUI_PASS       = os.getenv("XUI_PASS", "admin")
# ID входящего соединения (inbound) в x-ui — смотри в панели
XUI_INBOUND_ID = int(os.getenv("XUI_INBOUND_ID", "1"))

# ── YooKassa (оплата) ─────────────────────────
# Получи на yookassa.ru → Интеграция → Ключи API
YOOKASSA_SHOP_ID    = os.getenv("YOOKASSA_SHOP_ID", "")
YOOKASSA_SECRET_KEY = os.getenv("YOOKASSA_SECRET_KEY", "")

# ── Railway публичный URL (для webhook оплаты) ─
# Railway автоматически даёт домен: https://xxx.up.railway.app
API_BASE_URL = os.getenv("RAILWAY_PUBLIC_DOMAIN", "https://your-app.up.railway.app")
if not API_BASE_URL.startswith("http"):
    API_BASE_URL = "https://" + API_BASE_URL
