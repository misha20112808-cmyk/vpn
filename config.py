# ══════════════════════════════════════════════
#  траваVPN — Конфигурация
#  На Railway все значения берутся из переменных окружения
# ══════════════════════════════════════════════

import os

# Токен от @BotFather → Railway: BOT_TOKEN
BOT_TOKEN = os.getenv("BOT_TOKEN", "8749681524:AAGhxjcnoy8uBmcwOy_9fMdZ-6Obqq-8nFs")

# Ссылка на Mini App (HTML задеплоенный на Netlify)
# → Railway: MINI_APP_URL
MINI_APP_URL = os.getenv("MINI_APP_URL", "https://lucky-cannoli-218c0e.netlify.app/")

# Твой Telegram ID → Railway: ADMIN_ID
ADMIN_ID = int(os.getenv("ADMIN_ID", "1655167987"))

# IP-адрес сервера Aeza Stockholm → Railway: SERVER_HOST
SERVER_HOST = os.getenv("SERVER_HOST", "147.45.75.115")
