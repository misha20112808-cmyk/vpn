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
