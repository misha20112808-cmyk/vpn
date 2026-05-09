"""
траваVPN — Telegram Bot
Запуск: python bot.py
"""

import logging
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    WebAppInfo, ReplyKeyboardMarkup, KeyboardButton,
)
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import BOT_TOKEN, MINI_APP_URL, ADMIN_ID, SERVER_HOST
from database import Database
from ping_monitor import get_ping, ping_emoji, ping_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp  = Dispatcher(storage=MemoryStorage())
db  = Database()


# ── FSM ──────────────────────────────────────────────────────
class BroadcastState(StatesGroup):
    waiting_message = State()

class SupportReplyState(StatesGroup):
    waiting_reply = State()


# ── КЛАВИАТУРЫ ───────────────────────────────────────────────
def main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🌿 Открыть траваVPN", web_app=WebAppInfo(url=MINI_APP_URL))],
        [KeyboardButton(text="📋 Мой конфиг"), KeyboardButton(text="📊 Статистика")],
        [KeyboardButton(text="💳 Подписка"),   KeyboardButton(text="🌍 Сервер")],
        [KeyboardButton(text="🆘 Поддержка")],
    ], resize_keyboard=True)

def sub_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚡ Базовый — 150 руб/мес",  callback_data="buy_basic")],
        [InlineKeyboardButton(text="🚀 PRO — 250 руб/мес",      callback_data="buy_pro")],
        [InlineKeyboardButton(text="♾️ Безлимит — 400 руб/мес", callback_data="buy_unlimited")],
    ])


# ── /start ───────────────────────────────────────────────────
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user = message.from_user
    db.add_user(user.id, user.username or "", user.full_name)

    ping     = await get_ping(SERVER_HOST)
    icon     = ping_emoji(ping["ms"])
    ping_str = f"{ping['ms']} мс" if ping["ms"] else "—"

    await message.answer(
        f"🌿 Привет, <b>{user.first_name}</b>!\n\n"
        f"Добро пожаловать в <b>траваVPN</b> — быстрый VPN.\n\n"
        f"🔒 Протокол: <b>VLESS Reality</b>\n"
        f"🇸🇪 Сервер: <b>Stockholm</b> {icon} {ping_str}\n\n"
        f"Нажми кнопку ниже чтобы открыть приложение 👇",
        parse_mode="HTML",
        reply_markup=main_keyboard()
    )
    log.info(f"Старт: {user.id} @{user.username}")


# ── /admin ───────────────────────────────────────────────────
@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    stats    = db.get_stats()
    ping     = await get_ping(SERVER_HOST)
    icon     = ping_emoji(ping["ms"])
    ping_str = f"{ping['ms']} мс" if ping["ms"] else "недоступен"

    await message.answer(
        f"🛠 <b>Админ-панель траваVPN</b>\n\n"
        f"👥 Пользователей: <b>{stats['total_users']}</b>\n"
        f"✅ Активных подписок: <b>{stats['active_subs']}</b>\n"
        f"📅 Новых сегодня: <b>{stats['today_users']}</b>\n\n"
        f"🇸🇪 Stockholm {icon} <b>{ping_str}</b>\n\n"
        f"<b>Команды:</b>\n"
        f"/adduser [id] [basic/pro/unlimited] — выдать подписку\n"
        f"/setconfig [id] [vless://...] — выдать конфиг\n"
        f"/broadcast — рассылка всем",
        parse_mode="HTML"
    )


# ── /adduser ─────────────────────────────────────────────────
@dp.message(Command("adduser"))
async def cmd_adduser(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    args = message.text.split()
    if len(args) < 3:
        await message.answer("Использование: /adduser [user_id] [basic/pro/unlimited]")
        return

    user_id = int(args[1])
    plan    = args[2]
    plans   = {"basic": (30, 150), "pro": (100, 250), "unlimited": (999999, 400)}
    traffic_gb, _ = plans.get(plan, (30, 150))

    db.activate_subscription(user_id, plan, 30, traffic_gb)
    await message.answer(f"✅ Подписка <b>{plan.upper()}</b> активирована для <code>{user_id}</code>", parse_mode="HTML")

    try:
        await bot.send_message(
            user_id,
            f"🎉 <b>Подписка активирована!</b>\n\n"
            f"📦 План: <b>{plan.upper()}</b>\n"
            f"📅 Действует: <b>30 дней</b>\n\n"
            f"Нажми 📋 Мой конфиг чтобы получить конфиг для подключения.",
            parse_mode="HTML",
            reply_markup=main_keyboard()
        )
    except Exception:
        pass


# ── /setconfig ───────────────────────────────────────────────
@dp.message(Command("setconfig"))
async def cmd_setconfig(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    # Формат: /setconfig [user_id] [vless://...]
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("Использование: /setconfig [user_id] [vless://...]")
        return

    user_id    = int(parts[1])
    config_str = parts[2].strip()

    db.set_config(user_id, config_str)
    await message.answer(f"✅ Конфиг выдан пользователю <code>{user_id}</code>", parse_mode="HTML")

    try:
        await bot.send_message(
            user_id,
            f"🌿 <b>Твой конфиг готов!</b>\n\n"
            f"Открой приложение → раздел 📋 Конфиг\n"
            f"Там ты найдёшь строку подключения и QR-код.",
            parse_mode="HTML",
            reply_markup=main_keyboard()
        )
    except Exception:
        pass


# ── /broadcast ───────────────────────────────────────────────
@dp.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("✍️ Напиши сообщение для рассылки:")
    await state.set_state(BroadcastState.waiting_message)

@dp.message(BroadcastState.waiting_message)
async def do_broadcast(message: types.Message, state: FSMContext):
    await state.clear()
    users  = db.get_all_users()
    sent   = 0
    failed = 0
    status = await message.answer(f"📤 Рассылаю... 0/{len(users)}")

    for i, uid in enumerate(users):
        try:
            await bot.send_message(uid, message.text, parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1
        if i % 20 == 0:
            try:
                await status.edit_text(f"📤 Рассылаю... {i}/{len(users)}")
            except Exception:
                pass
        await asyncio.sleep(0.05)

    await status.edit_text(f"✅ Готово! Отправлено: {sent}, ошибок: {failed}")


# ── КНОПКА: Мой конфиг ───────────────────────────────────────
@dp.message(F.text == "📋 Мой конфиг")
async def show_config(message: types.Message):
    sub    = db.get_subscription(message.from_user.id)
    config = db.get_config(message.from_user.id)

    if not sub:
        await message.answer(
            "❌ У тебя нет активной подписки.\n\nКупи подписку 👇",
            reply_markup=sub_keyboard()
        )
        return

    if not config:
        await message.answer(
            "⏳ Конфиг ещё не выдан.\n\nОбратись в поддержку — выдадим вручную.",
        )
        return

    await message.answer(
        f"📋 <b>Твой конфиг</b>\n\n"
        f"🇸🇪 Сервер: <b>Stockholm</b>\n"
        f"🔒 Протокол: <b>VLESS Reality</b>\n\n"
        f"<code>{config}</code>\n\n"
        f"👆 Нажми чтобы скопировать\n\n"
        f"<b>Как подключиться:</b>\n"
        f"• Android → <b>v2rayNG</b> → + → Импорт из буфера\n"
        f"• iPhone → <b>Streisand</b> → + → Сканировать QR\n"
        f"• Windows → <b>Nekoray</b> → Сервер → Из буфера",
        parse_mode="HTML"
    )


# ── КНОПКА: Статистика ────────────────────────────────────────
@dp.message(F.text == "📊 Статистика")
async def show_stats(message: types.Message):
    sub = db.get_subscription(message.from_user.id)
    if not sub:
        await message.answer("📊 Нет активной подписки.", reply_markup=sub_keyboard())
        return

    ping     = await get_ping(SERVER_HOST)
    icon     = ping_emoji(ping["ms"])
    ping_str = f"{ping['ms']} мс" if ping["ms"] else "—"

    plan  = sub.get("plan", "—").upper()
    limit = sub.get("traffic_gb", 100)
    used  = sub.get("traffic_used_gb", 0)
    left  = limit - used
    days  = sub.get("days_left", "—")

    await message.answer(
        f"📊 <b>Статистика</b>\n\n"
        f"📦 Тариф: <b>{plan}</b>\n"
        f"📅 Осталось дней: <b>{days}</b>\n\n"
        f"📈 Использовано: <b>{used} GB</b>\n"
        f"📉 Осталось: <b>{left} GB</b>\n"
        f"💾 Всего: <b>{limit} GB</b>\n\n"
        f"🇸🇪 Stockholm {icon} <b>{ping_str}</b>",
        parse_mode="HTML"
    )


# ── КНОПКА: Подписка ──────────────────────────────────────────
@dp.message(F.text == "💳 Подписка")
async def show_subscription(message: types.Message):
    await message.answer(
        f"💳 <b>Тарифы траваVPN</b>\n\n"
        f"⚡ <b>Базовый</b> — 150 руб/мес\n"
        f"   └ 30 GB трафика\n\n"
        f"🚀 <b>PRO</b> — 250 руб/мес ⭐\n"
        f"   └ 100 GB трафика\n\n"
        f"♾️ <b>Безлимит</b> — 400 руб/мес\n"
        f"   └ Без ограничений\n\n"
        f"Все тарифы: VLESS Reality, сервер Stockholm.",
        parse_mode="HTML",
        reply_markup=sub_keyboard()
    )


# ── КНОПКА: Сервер ────────────────────────────────────────────
@dp.message(F.text == "🌍 Сервер")
async def show_server(message: types.Message):
    ping     = await get_ping(SERVER_HOST)
    icon     = ping_emoji(ping["ms"])
    ping_str = f"{ping['ms']} мс" if ping["ms"] else "недоступен"
    status   = "🟢 Онлайн" if ping["status"] == "online" else "🔴 Недоступен"

    await message.answer(
        f"🌍 <b>Сервер траваVPN</b>\n\n"
        f"🇸🇪 <b>Stockholm</b>\n"
        f"🏢 Провайдер: <b>Aeza</b>\n"
        f"⚡ Пинг: {icon} <b>{ping_str}</b>\n"
        f"📶 Статус: <b>{status}</b>\n"
        f"🔒 Протокол: <b>VLESS Reality</b>",
        parse_mode="HTML"
    )


# ── КНОПКА: Поддержка ─────────────────────────────────────────
@dp.message(F.text == "🆘 Поддержка")
async def show_support(message: types.Message):
    await message.answer(
        f"🆘 <b>Поддержка траваVPN</b>\n\n"
        f"Напиши свой вопрос — и мы ответим в личку.\n\n"
        f"Или открой мини-апп → раздел 💬 Помощь",
        parse_mode="HTML"
    )


# ── CALLBACK: Покупка ─────────────────────────────────────────
@dp.callback_query(F.data.startswith("buy_"))
async def handle_buy(callback: types.CallbackQuery):
    plan = callback.data.replace("buy_", "")
    info = {
        "basic":     ("Базовый",  "150 руб", "30 GB"),
        "pro":       ("PRO",      "250 руб", "100 GB"),
        "unlimited": ("Безлимит", "400 руб", "∞ GB"),
    }
    name, price, traffic = info.get(plan, ("?", "?", "?"))

    await callback.message.answer(
        f"💳 <b>Оплата — {name}</b>\n\n"
        f"Сумма: <b>{price}/месяц</b>\n"
        f"Трафик: <b>{traffic}</b>\n\n"
        f"Напиши в поддержку — выставим счёт.\n"
        f"Принимаем: карты РФ, USDT, BTC.",
        parse_mode="HTML"
    )
    await callback.answer()


# ── ПОДДЕРЖКА: входящее сообщение от пользователя ────────────
# Когда ADMIN отвечает на пересланное сообщение — бот пересылает ответ юзеру
@dp.message(F.reply_to_message & F.from_user.id == ADMIN_ID)
async def admin_reply_to_user(message: types.Message):
    # Ищем user_id в тексте пересланного сообщения
    original = message.reply_to_message.text or ""
    user_id  = None
    for line in original.splitlines():
        if "ID:" in line:
            try:
                user_id = int(line.split("ID:")[-1].strip().replace("<code>", "").replace("</code>", ""))
            except Exception:
                pass

    if not user_id:
        await message.answer("⚠️ Не удалось определить пользователя. Убедись что отвечаешь на сообщение поддержки.")
        return

    try:
        await bot.send_message(
            user_id,
            f"📩 <b>Ответ поддержки траваVPN:</b>\n\n{message.text}",
            parse_mode="HTML"
        )
        await message.answer(f"✅ Ответ отправлен пользователю <code>{user_id}</code>", parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: {e}")


# ── ЗАПУСК ───────────────────────────────────────────────────
async def main():
    log.info("🌿 траваVPN Bot запускается...")
    asyncio.create_task(ping_loop(SERVER_HOST))
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())
