# ══════════════════════════════════════════════
#  траваVPN — Конфигурация
#  На Railway все значения берутся из переменных окружения
# ══════════════════════════════════════════════

import os

# Токен от @BotFather → Railway: BOT_TOKEN
BOT_TOKEN = os.getenv("BOT_TOKEN", "ВАШ_ТОКЕН_ЗДЕСЬ")

# Ссылка на Mini App (HTML задеплоенный на Netlify)
# → Railway: MINI_APP_URL
MINI_APP_URL = os.getenv("MINI_APP_URL", "https://your-app.netlify.app")

# Твой Telegram ID → Railway: ADMIN_ID
ADMIN_ID = int(os.getenv("ADMIN_ID", "123456789"))

# IP-адрес сервера Aeza Stockholm → Railway: SERVER_HOST
SERVER_HOST = os.getenv("SERVER_HOST", "127.0.0.1")
