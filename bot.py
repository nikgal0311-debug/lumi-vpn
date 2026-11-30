 import asyncio
import os
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from dotenv import load_dotenv

from db import (
    init_db, register_user, get_user, count_users, list_users,
    set_demo_subscription, set_blocked, is_blocked, get_user_ids
)

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "").strip().lstrip("@")
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://t.me/").strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не задан. Скопируйте .env.example в .env и добавьте токен.")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
MAIN_BUTTONS = [
    "🔑 Подключить VPN", "🌍 Выбрать сервер", "👤 Мой профиль",
    "💳 Купить подписку", "🎁 Бесплатный период", "🆘 Поддержка", "📢 Наш канал",
]

def main_keyboard():
    kb = ReplyKeyboardBuilder()
    for item in MAIN_BUTTONS:
        kb.button(text=item)
    kb.adjust(2, 2, 2, 1)
    return kb.as_markup(resize_keyboard=True)

def admin_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Статистика", callback_data="adm:stats")
    kb.button(text="👥 Пользователи", callback_data="adm:users")
    kb.button(text="📣 Рассылка", callback_data="adm:broadcast")
    kb.button(text="🚫 Заблокировать", callback_data="adm:block")
    kb.button(text="✅ Разблокировать", callback_data="adm:unblock")
    kb.adjust(2, 1, 2)
    return kb.as_markup()

def servers_keyboard():
    kb = InlineKeyboardBuilder()
    for code, title in [("nl", "🇳🇱 Нидерланды"), ("de", "🇩🇪 Германия"), ("fi", "🇫🇮 Финляндия"), ("us", "🇺🇸 США")]:
        kb.button(text=title, callback_data=f"server:{code}")
    kb.adjust(2)
    return kb.as_markup()

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

@dp.message(CommandStart())
async def start(message: Message):
    uid = message.from_user.id
    if await is_blocked(uid):
        await message.answer("⛔ Доступ к Lumi VPN ограничен. Если это ошибка, свяжитесь с поддержкой.")
        return

    await register_user(uid, message.from_user.username, message.from_user.first_name or "")

    # Первое сообщение после нажатия Start
    await message.answer(
        "💜 <b>LUMI VPN</b>\n\n"
        "Приветствуем тебя! Рады, что ты с нами. ✨\n\n"
        "Добро пожаловать в Lumi VPN — пространство простого и удобного управления VPN-сервисом.\n\n"
        "🌐 Выбирай сервер и знакомься с доступными локациями.\n"
        "🔐 Управляй своим профилем и статусом подписки.\n"
        "🎁 Изучай демо-возможности сервиса.\n\n"
        "Твой личный кабинет уже готов. Выбери нужный раздел в меню ниже 👇\n\n"
        "⚠️ <b>Демонстрационная версия:</b> реальные VPN-подключения и платежи пока не подключены.",
        reply_markup=main_keyboard(), parse_mode="HTML"
    )

@dp.message(Command("id"))
async def show_id(message: Message):
    await message.answer(f"Твой Telegram ID: <code>{message.from_user.id}</code>", parse_mode="HTML")

@dp.message(F.text == "👤 Мой профиль")
async def profile(message: Message):
    uid = message.from_user.id
    if await is_blocked(uid):
        return
    await register_user(uid, message.from_user.username, message.from_user.first_name or "")
    user = await get_user(uid)
    await message.answer(
        "👤 <b>Твой профиль Lumi VPN</b>\n\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"👤 Имя: {escape(user['first_name'] or '—')}\n"
        f"🔗 Username: @{escape(user['username'] or 'не указан')}\n"
        f"📅 Первый запуск: {escape(user['registered_at'])}\n"
        f"💎 Статус: {'Демо активен' if user['subscription_active'] else 'Не активна'}",
        parse_mode="HTML", reply_markup=main_keyboard()
    )

@dp.message(F.text == "🌍 Выбрать сервер")
async def choose_server(message: Message):
    if await is_blocked(message.from_user.id):
        return
    await message.answer(
        "🌍 <b>Выбери сервер</b>\nСписок демонстрационный. Реальные VPN-конфигурации пока не выдаются.",
        reply_markup=servers_keyboard(), parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("server:"))
async def server_selected(callback: CallbackQuery):
    names = {"nl": "Нидерланды", "de": "Германия", "fi": "Финляндия", "us": "США"}
    code = callback.data.split(":", 1)[1]
    await callback.answer()
    await callback.message.answer(
        f"🌍 Выбран сервер: <b>{names.get(code, 'Неизвестный сервер')}</b>\n"
        "Статус: 🟡 демо\nРеальное подключение пока не настроено.",
        parse_mode="HTML", reply_markup=main_keyboard()
    )

@dp.message(F.text == "🔑 Подключить VPN")
async def connect(message: Message):
    if not await is_blocked(message.from_user.id):
        await message.answer("🔑 <b>Подключение Lumi VPN</b>\nФункция находится в разработке. Реальный VPN пока не подключён.",
                             parse_mode="HTML", reply_markup=main_keyboard())

@dp.message(F.text == "💳 Купить подписку")
async def buy(message: Message):
    if not await is_blocked(message.from_user.id):
        await message.answer("💳 Оплата пока не подключена. Это демонстрационный экран, деньги не списываются.",
                             reply_markup=main_keyboard())

@dp.message(F.text == "🎁 Бесплатный период")
async def trial(message: Message):
    uid = message.from_user.id
    if await is_blocked(uid):
        return
    user = await get_user(uid)
    if user and user["trial_used"]:
        await message.answer("🎁 Ты уже использовал демо-период.", reply_markup=main_keyboard())
        return
    await set_demo_subscription(uid, trial=True)
    await message.answer("🎁 Демо-статус включён в профиле. Реальный VPN-доступ не предоставляется.",
                         reply_markup=main_keyboard())

@dp.message(F.text == "🆘 Поддержка")
async def support(message: Message):
    if await is_blocked(message.from_user.id):
        return
    text = f"🆘 Поддержка: @{SUPPORT_USERNAME}" if SUPPORT_USERNAME else "🆘 Контакт поддержки пока не настроен."
    await message.answer(text, reply_markup=main_keyboard())

@dp.message(F.text == "📢 Наш канал")
async def channel(message: Message):
    if not await is_blocked(message.from_user.id):
        await message.answer(f"📢 Новости Lumi VPN:\n{CHANNEL_URL}", reply_markup=main_keyboard())

@dp.message(Command("admin"))
async def admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа.")
        return
    await message.answer("🛠 <b>Панель администратора Lumi VPN</b>", reply_markup=admin_keyboard(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("adm:"))
async def admin_actions(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    action = callback.data.split(":", 1)[1]
    await callback.answer()
    if action == "stats":
        await callback.message.answer(f"📊 Всего пользователей: <b>{await count_users()}</b>", parse_mode="HTML")
    elif action == "users":
        rows = await list_users(20)
        if not rows:
            await callback.message.answer("Пользователей пока нет.")
        else:
            lines = ["👥 <b>Последние 20 пользователей</b>"]
            for row in rows:
                lines.append(f"• <code>{row['user_id']}</code> — @{escape(row['username'] or 'нет username')} — {escape(row['registered_at'])}")
            await callback.message.answer("\n".join(lines), parse_mode="HTML")
    elif action in ("block", "unblock"):
        await callback.message.answer(
            "Отправь команду:\n/block ID — заблокировать\n/unblock ID — разблокировать"
        )
    elif action == "broadcast":
        await callback.message.answer("Отправь /broadcast Текст сообщения — бот разошлёт его всем зарегистрированным пользователям.")

@dp.message(Command("block"))
async def block_user(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /block TELEGRAM_ID")
        return
    await set_blocked(int(parts[1]), True)
    await message.answer("🚫 Пользователь заблокирован, если он есть в базе.")

@dp.message(Command("unblock"))
async def unblock_user(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /unblock TELEGRAM_ID")
        return
    await set_blocked(int(parts[1]), False)
    await message.answer("✅ Пользователь разблокирован, если он есть в базе.")

@dp.message(Command("broadcast"))
async def broadcast(message: Message):
    if not is_admin(message.from_user.id):
        return
    text = (message.text or "").partition(" ")[2].strip()
    if not text:
        await message.answer("Формат: /broadcast Текст сообщения")
        return
    ids = await get_user_ids()
    sent = failed = 0
    for uid in ids:
        try:
            if not await is_blocked(uid):
                await bot.send_message(uid, text)
                sent += 1
        except Exception:
            failed += 1
    await message.answer(f"📣 Рассылка завершена.\nОтправлено: {sent}\nНе доставлено: {failed}")

async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
