"""
траваVPN — Оплата через YooKassa (ЮКасса)
Создаёт платёж → при успехе автоматически выдаёт подписку и конфиг
"""

import asyncio
import aiohttp
import logging
import base64
import json
import uuid
from datetime import datetime

from config import YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY, API_BASE_URL
from database import Database
from xui_api import xui

log = logging.getLogger(__name__)
db = Database()

PLANS = {
    'basic':     {'price': 150, 'days': 30, 'gb': 30,     'name': 'Базовый'},
    'pro':       {'price': 250, 'days': 30, 'gb': 100,    'name': 'PRO'},
    'unlimited': {'price': 400, 'days': 30, 'gb': 999999, 'name': 'Безлимит'},
}


def _auth_header() -> str:
    creds = f'{YOOKASSA_SHOP_ID}:{YOOKASSA_SECRET_KEY}'
    return 'Basic ' + base64.b64encode(creds.encode()).decode()


async def create_payment(user_id: int, plan: str) -> dict | None:
    """
    Создаёт платёж в ЮКассе.
    Возвращает {'payment_id': ..., 'confirmation_url': ...}
    """
    p = PLANS.get(plan)
    if not p:
        return None

    idempotence_key = str(uuid.uuid4())
    payload = {
        "amount": {"value": str(p['price']) + ".00", "currency": "RUB"},
        "confirmation": {
            "type": "redirect",
            "return_url": f"{API_BASE_URL}/api/payment/success?user_id={user_id}&plan={plan}"
        },
        "capture": True,
        "description": f"траваVPN — {p['name']} на 30 дней",
        "metadata": {"user_id": str(user_id), "plan": plan},
    }

    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                'https://api.yookassa.ru/v3/payments',
                headers={
                    'Authorization': _auth_header(),
                    'Content-Type': 'application/json',
                    'Idempotence-Key': idempotence_key,
                },
                json=payload,
                timeout=aiohttp.ClientTimeout(total=15)
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    payment_id = data['id']
                    url = data['confirmation']['confirmation_url']
                    db.add_payment(user_id, p['price'], plan)
                    db.save_payment_id(user_id, payment_id, plan)
                    log.info(f'✅ Платёж создан: user={user_id} plan={plan} id={payment_id}')
                    return {'payment_id': payment_id, 'confirmation_url': url, 'plan': plan}
                else:
                    err = await r.text()
                    log.error(f'YooKassa error {r.status}: {err}')
    except Exception as e:
        log.error(f'create_payment error: {e}')
    return None


async def check_payment(payment_id: str) -> str:
    """Проверяет статус платежа: pending / succeeded / canceled"""
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f'https://api.yookassa.ru/v3/payments/{payment_id}',
                headers={'Authorization': _auth_header()},
                timeout=aiohttp.ClientTimeout(total=10)
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    return data.get('status', 'pending')
    except Exception as e:
        log.error(f'check_payment error: {e}')
    return 'pending'


async def activate_after_payment(user_id: int, plan: str, bot=None) -> bool:
    """
    Вызывается когда платёж подтверждён.
    1. Активирует подписку в БД
    2. Создаёт клиента в x-ui
    3. Строит vless:// ссылку
    4. Записывает конфиг в БД
    5. Уведомляет пользователя в Telegram
    """
    p = PLANS.get(plan, PLANS['basic'])

    # 1. Активируем подписку
    db.activate_subscription(user_id, plan, p['days'], p['gb'])
    log.info(f'✅ Подписка {plan} активирована для {user_id}')

    # 2. Создаём клиента в x-ui
    client = await xui.add_client(user_id, plan, p['gb'], p['days'])

    config_str = ''
    if client:
        # 3. Получаем данные inbound и строим vless://
        inbound = await xui.get_inbound_info()
        if inbound:
            config_str = xui.build_vless_link(
                client['uuid'], inbound,
                remark=f'траваVPN-{plan}'
            )
            log.info(f'✅ vless:// сгенерирован для {user_id}')

    if config_str:
        db.set_config(user_id, config_str)
    else:
        log.warning(f'⚠️ Конфиг не создан для {user_id}, выдадим вручную')

    # 4. Уведомляем в Telegram
    if bot:
        try:
            msg = (
                f"🎉 <b>Оплата прошла! Подписка активна.</b>\n\n"
                f"📦 Тариф: <b>{p['name']}</b>\n"
                f"📅 Действует: <b>30 дней</b>\n\n"
            )
            if config_str:
                msg += (
                    f"✅ Конфиг готов — открой приложение!\n"
                    f"Нажми 🌿 <b>Открыть траваVPN</b> → вкладка Конфиг\n\n"
                    f"<code>{config_str}</code>"
                )
            else:
                msg += "⏳ Конфиг будет выдан в течение нескольких минут."
            await bot.send_message(user_id, msg, parse_mode='HTML')
        except Exception as e:
            log.error(f'notify user error: {e}')

    return bool(config_str)
