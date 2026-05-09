"""
траваVPN — Speed Test эндпоинт
Добавляется в api_server.py
Клиент скачивает тестовый файл с сервера и замеряет скорость
"""

import os
import time
from aiohttp import web

routes = web.RouteTableDef()

# Генерируем тестовый файл 5MB при старте
TEST_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
TEST_DATA = os.urandom(TEST_FILE_SIZE)


@routes.get('/api/speedtest/download')
async def speedtest_download(request):
    """Отдаёт 5MB случайных данных — клиент замеряет время"""
    return web.Response(
        body=TEST_DATA,
        content_type='application/octet-stream',
        headers={
            'Cache-Control': 'no-cache, no-store',
            'Access-Control-Allow-Origin': '*',
        }
    )


@routes.post('/api/speedtest/upload')
async def speedtest_upload(request):
    """Принимает данные от клиента — замеряет upload"""
    start = time.time()
    await request.read()
    elapsed = time.time() - start
    size_mb = request.content_length / (1024 * 1024) if request.content_length else 1
    speed_mbps = round((size_mb * 8) / elapsed, 1) if elapsed > 0 else 0
    return web.json_response({'speed_mbps': speed_mbps})
