"""
траваVPN — x-ui / 3x-ui API клиент
Автоматически создаёт пользователей в x-ui после оплаты
"""

import aiohttp
import asyncio
import logging
import uuid
import json
from config import XUI_HOST, XUI_USER, XUI_PASS, XUI_INBOUND_ID

log = logging.getLogger(__name__)


class XuiAPI:
    def __init__(self):
        self.base = XUI_HOST.rstrip('/')
        self.session = None
        self._cookies = None

    async def _get_session(self):
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session

    async def login(self) -> bool:
        try:
            s = await self._get_session()
            async with s.post(
                f'{self.base}/login',
                data={'username': XUI_USER, 'password': XUI_PASS},
                ssl=False, timeout=aiohttp.ClientTimeout(total=10)
            ) as r:
                if r.status == 200:
                    self._cookies = s.cookie_jar
                    log.info('✅ x-ui: авторизация успешна')
                    return True
        except Exception as e:
            log.error(f'x-ui login error: {e}')
        return False

    async def add_client(self, user_id: int, plan: str, traffic_gb: int, days: int) -> dict | None:
        """
        Добавляет клиента в inbound и возвращает vless:// строку
        """
        plans = {
            'basic':     30,
            'pro':       100,
            'unlimited': 0,   # 0 = безлимит в x-ui
        }
        gb = plans.get(plan, 30) * 1024 * 1024 * 1024  # в байты

        client_uuid = str(uuid.uuid4())
        email = f'user_{user_id}_{plan}'

        import time
        expire_ms = int((time.time() + days * 86400) * 1000)

        client = {
            "id": client_uuid,
            "alterId": 0,
            "email": email,
            "limitIp": 2,
            "totalGB": gb,
            "expiryTime": expire_ms,
            "enable": True,
            "tgId": str(user_id),
            "subId": f'trava_{user_id}',
            "flow": "xtls-rprx-vision"
        }

        if not await self.login():
            return None

        try:
            s = await self._get_session()
            async with s.post(
                f'{self.base}/panel/api/inbounds/addClient',
                json={"id": XUI_INBOUND_ID, "settings": json.dumps({"clients": [client]})},
                ssl=False, timeout=aiohttp.ClientTimeout(total=15)
            ) as r:
                data = await r.json()
                if data.get('success'):
                    log.info(f'✅ x-ui: клиент {user_id} создан, uuid={client_uuid}')
                    return {'uuid': client_uuid, 'email': email}
        except Exception as e:
            log.error(f'x-ui addClient error: {e}')
        return None

    async def get_inbound_info(self) -> dict | None:
        """Получает данные inbound для построения vless:// строки"""
        if not await self.login():
            return None
        try:
            s = await self._get_session()
            async with s.get(
                f'{self.base}/panel/api/inbounds/get/{XUI_INBOUND_ID}',
                ssl=False, timeout=aiohttp.ClientTimeout(total=10)
            ) as r:
                data = await r.json()
                if data.get('success'):
                    return data.get('obj')
        except Exception as e:
            log.error(f'x-ui getInbound error: {e}')
        return None

    def build_vless_link(self, client_uuid: str, inbound: dict, remark: str = 'траваVPN') -> str:
        """
        Строит vless:// строку из данных inbound и uuid клиента
        """
        try:
            stream = json.loads(inbound.get('streamSettings', '{}'))
            reality = stream.get('realitySettings', {})
            server_names = reality.get('serverNames', [''])
            public_key = reality.get('settings', {}).get('publicKey', '')
            short_ids = reality.get('shortIds', [''])
            fp = reality.get('settings', {}).get('fingerprint', 'chrome')

            from config import SERVER_HOST
            host = inbound.get('listen') or SERVER_HOST
            port = inbound.get('port', 443)
            sni = server_names[0] if server_names else 'google.com'
            sid = short_ids[0] if short_ids else ''

            link = (
                f"vless://{client_uuid}@{host}:{port}"
                f"?type=tcp&security=reality"
                f"&pbk={public_key}"
                f"&fp={fp}"
                f"&sni={sni}"
                f"&sid={sid}"
                f"&flow=xtls-rprx-vision"
                f"#{remark}"
            )
            return link
        except Exception as e:
            log.error(f'build_vless_link error: {e}')
            return ''


xui = XuiAPI()
