"""
траваVPN — API сервер для Mini App
Запуск: python api_server.py
Порт: 8080
"""

import asyncio
import logging
import os
import time
from aiohttp import web

from config import BOT_TOKEN, ADMIN_ID, SERVER_HOST
from database import Database
from ping_monitor import get_ping

log = logging.getLogger(__name__)
db  = Database()

# Тестовый файл для speed test (5 MB)
TEST_DATA = os.urandom(5 * 1024 * 1024)

routes = web.RouteTableDef()


# ── ПИНГ ──────────────────────────────────────────────────────
@routes.get('/api/ping')
async def api_ping(request):
    result = await get_ping(SERVER_HOST)
    return web.json_response(result)


# ── ДАННЫЕ ПОЛЬЗОВАТЕЛЯ ───────────────────────────────────────
@routes.get('/api/user/{user_id}')
async def api_user(request):
    user_id  = int(request.match_info['user_id'])
    sub      = db.get_subscription(user_id)
    config   = db.get_config(user_id)
    sub_link = db.get_sub_link(user_id)
    return web.json_response({
        'subscription': sub,
        'config': config,
        'sub_link': sub_link,
    })


# ── ПОДДЕРЖКА ─────────────────────────────────────────────────
@routes.post('/api/support')
async def api_support(request):
    try:
        data     = await request.json()
        user_id  = data.get('user_id', 0)
        username = data.get('username', 'Пользователь')
        message  = data.get('message', '').strip()
        if not message:
            return web.json_response({'ok': False}, status=400)

        import aiohttp
        text = (
            f"📩 <b>Сообщение поддержки</b>\n\n"
            f"👤 От: <b>{username}</b>\n"
            f"🆔 ID: <code>{user_id}</code>\n\n"
            f"💬 {message}"
        )
        async with aiohttp.ClientSession() as session:
            await session.post(
                f'https://api.telegram.org/bot{BOT_TOKEN}/sendMessage',
                json={'chat_id': ADMIN_ID, 'text': text, 'parse_mode': 'HTML'}
            )
        return web.json_response({'ok': True})
    except Exception as e:
        log.error(f'Support error: {e}')
        return web.json_response({'ok': False}, status=500)


# ── SPEED TEST: DOWNLOAD ──────────────────────────────────────
@routes.get('/api/speedtest/download')
async def speedtest_download(request):
    """Отдаёт 5MB — клиент замеряет время скачивания"""
    return web.Response(
        body=TEST_DATA,
        content_type='application/octet-stream',
        headers={
            'Cache-Control': 'no-cache, no-store',
            'Access-Control-Allow-Origin': '*',
        }
    )


# ── SPEED TEST: UPLOAD ────────────────────────────────────────
@routes.post('/api/speedtest/upload')
async def speedtest_upload(request):
    """Принимает данные — замеряет upload скорость"""
    start = time.time()
    await request.read()
    elapsed  = time.time() - start
    size_mb  = (request.content_length or 1024*1024) / (1024 * 1024)
    speed    = round((size_mb * 8) / elapsed, 1) if elapsed > 0 else 0
    return web.json_response(
        {'speed_mbps': speed},
        headers={'Access-Control-Allow-Origin': '*'}
    )


# ── CORS preflight ────────────────────────────────────────────
@routes.options('/api/speedtest/upload')
async def speedtest_upload_cors(request):
    return web.Response(headers={
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'POST',
        'Access-Control-Allow-Headers': 'Content-Type',
    })


# ── SPEEDTEST ─────────────────────────────────────────────
# Отдаёт случайные байты для замера скорости.
# Создаётся на лету — не нужен файл на диске.
@routes.get('/speedtest/10mb.bin')
async def speedtest_file(request):
    SIZE = 10 * 1024 * 1024  # 10 MB
    headers = {
        'Content-Type': 'application/octet-stream',
        'Content-Length': str(SIZE),
        'Cache-Control': 'no-store',
        'Access-Control-Allow-Origin': '*',
    }
    # Стримим кусками по 64KB чтобы не грузить память
    async def generate():
        chunk = b'\x00' * 65536
        sent = 0
        while sent < SIZE:
            yield chunk[:min(65536, SIZE - sent)]
            sent += 65536

    return web.Response(body=generate(), headers=headers)



# ── СОЗДАНИЕ ПЛАТЕЖА ──────────────────────────────────────────
@routes.post('/api/payment/create')
async def api_create_payment(request):
    try:
        from payment import create_payment, PLANS
        from config import YOOKASSA_SHOP_ID
        if not YOOKASSA_SHOP_ID:
            return web.json_response({'ok': False, 'error': 'Оплата не настроена'}, status=503)
        data    = await request.json()
        user_id = int(data.get('user_id', 0))
        plan    = data.get('plan', 'basic')
        if plan not in PLANS:
            return web.json_response({'ok': False, 'error': 'Неверный план'}, status=400)
        result = await create_payment(user_id, plan)
        if result:
            return web.json_response({'ok': True, **result})
        return web.json_response({'ok': False, 'error': 'Ошибка создания платежа'}, status=500)
    except Exception as e:
        log.error(f'payment create error: {e}')
        return web.json_response({'ok': False}, status=500)


# ── WEBHOOK ЮКассы ────────────────────────────────────────────
@routes.post('/api/payment/webhook')
async def api_payment_webhook(request):
    try:
        data   = await request.json()
        event  = data.get('event', '')
        obj    = data.get('object', {})
        status = obj.get('status', '')
        meta   = obj.get('metadata', {})
        user_id = int(meta.get('user_id', 0))
        plan    = meta.get('plan', 'basic')

        if event == 'payment.succeeded' or status == 'succeeded':
            log.info(f'💰 Оплата получена: user={user_id} plan={plan}')
            from payment import activate_after_payment
            # Получаем бота через импорт
            try:
                from bot import bot as tg_bot
            except Exception:
                tg_bot = None
            asyncio.create_task(activate_after_payment(user_id, plan, tg_bot))

        return web.json_response({'ok': True})
    except Exception as e:
        log.error(f'webhook error: {e}')
        return web.json_response({'ok': True})  # всегда 200 для ЮКассы


# ── ПРОВЕРКА СТАТУСА ПЛАТЕЖА ──────────────────────────────────
@routes.get('/api/payment/status/{payment_id}')
async def api_payment_status(request):
    try:
        from payment import check_payment
        pid    = request.match_info['payment_id']
        status = await check_payment(pid)
        return web.json_response({'status': status})
    except Exception as e:
        return web.json_response({'status': 'error'})


# ── СТРАНИЦА ПОСЛЕ ОПЛАТЫ ─────────────────────────────────────
@routes.get('/api/payment/success')
async def api_payment_success(request):
    user_id = request.rel_url.query.get('user_id', '0')
    plan    = request.rel_url.query.get('plan', 'basic')
    html = f"""<!DOCTYPE html><html><head><meta charset=UTF-8>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{{background:#060a08;color:#d8f0dc;font-family:sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;text-align:center;padding:20px}}
.box{{max-width:340px}}.ico{{font-size:64px;margin-bottom:20px}}.ttl{{font-size:22px;font-weight:700;margin-bottom:10px;color:#4cff72}}
.txt{{color:#6b9172;font-size:14px;line-height:1.6;margin-bottom:24px}}.btn{{display:inline-block;background:#4cff72;color:#050a06;padding:14px 28px;border-radius:12px;text-decoration:none;font-weight:700;font-size:15px}}</style>
</head><body><div class="box">
<div class="ico">🎉</div>
<div class="ttl">Оплата прошла!</div>
<div class="txt">Подписка активирована. Конфиг уже готов — открой бота и нажми «Мой конфиг».</div>
<a class="btn" href="https://t.me/">Вернуться в бот</a>
</div></body></html>"""
    return web.Response(text=html, content_type='text/html')


# ── ЗАПУСК ────────────────────────────────────────────────────
async def start_api():
    app = web.Application(client_max_size=10 * 1024 * 1024)  # макс 10MB upload
    app.add_routes(routes)
    app.router.add_static('/', path='.', name='static')

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 8080)
    await site.start()
    log.info('✅ API сервер запущен на порту 8080')
    # Если запускается напрямую — держим живым, иначе возвращаем управление


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
    asyncio.run(start_api())
