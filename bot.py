import asyncio
import os
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

from db import (
    init_db,
    register_user,
    get_user,
    count_users,
    list_users,
    set_blocked,
    is_blocked,
    get_user_ids,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {
    int(value.strip())
    for value in os.getenv("ADMIN_IDS", "").split(",")
    if value.strip().isdigit()
}
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "").strip().lstrip("@")
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://t.me/").strip()

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в переменных окружения.")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def main_keyboard():
    """Главное меню под приветственным сообщением (InlineKeyboard)."""
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="ϟ  Подключить VPN", callback_data="menu:connect")
    keyboard.button(text="◎  Выбрать сервер", callback_data="menu:servers")
    keyboard.button(text="♙  Мой профиль", callback_data="menu:profile")
    keyboard.button(text="▤  Купить подписку", callback_data="menu:buy")
    keyboard.button(text="✧  Пробный период", callback_data="menu:trial")
    keyboard.button(text="☏  Поддержка", callback_data="menu:support")
    keyboard.button(text="◈  Наш канал", callback_data="menu:channel")
    keyboard.adjust(1, 2, 2, 2)
    return keyboard.as_markup()


def admin_keyboard():
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="Статистика", callback_data="adm:stats")
    keyboard.button(text="Пользователи", callback_data="adm:users")
    keyboard.button(text="Рассылка", callback_data="adm:broadcast")
    keyboard.button(text="Заблокировать", callback_data="adm:block")
    keyboard.button(text="Разблокировать", callback_data="adm:unblock")
    keyboard.adjust(2, 1, 2)
    return keyboard.as_markup()


def servers_keyboard():
    keyboard = InlineKeyboardBuilder()
    for code, title in [
        ("nl", "🇳🇱 Нидерланды"),
        ("de", "🇩🇪 Германия"),
        ("fi", "🇫🇮 Финляндия"),
        ("us", "🇺🇸 США"),
    ]:
        keyboard.button(text=title, callback_data=f"server:{code}")
    keyboard.adjust(2)
    return keyboard.as_markup()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def user_is_blocked(user_id: int) -> bool:
    return await is_blocked(user_id)


@dp.message(CommandStart())
async def start(message: Message):
    user = message.from_user
    if user is None:
        return

    if await user_is_blocked(user.id):
        await message.answer("Доступ к сервису ограничен. Если это ошибка, обратитесь в поддержку.")
        return

    await register_user(user.id, user.username, user.first_name or "")
    banner_path = os.path.join(os.path.dirname(__file__), "lumi_banner.png")
    caption = (
        "💜 <b>LUMI VPN</b>\n\n"
        "Добро пожаловать в Lumi VPN — сервис простого и удобного управления VPN.\n\n"
        "♢ Обход белых списков\n"
        "♧ Игры с низким пингом\n"
        "✦ TikTok, Telegram и YouTube без вылетов и перебоев\n"
        "ϟ Высокая скорость и доступная цена\n\n"
        "Выбери нужный раздел в меню ниже 👇"
    )
    if os.path.exists(banner_path):
        await message.answer_photo(
            photo=FSInputFile(banner_path),
            caption=caption,
            reply_markup=main_keyboard(),
            parse_mode="HTML",
        )
    else:
        await message.answer(caption, reply_markup=main_keyboard(), parse_mode="HTML")


@dp.callback_query(F.data.startswith("menu:"))
async def menu_actions(callback: CallbackQuery):
    if await user_is_blocked(callback.from_user.id):
        await callback.answer("Доступ ограничен", show_alert=True)
        return

    action = callback.data.split(":", 1)[1]
    await callback.answer()

    if action == "connect":
        await callback.message.answer(
            "🔑 <b>Подключение Lumi VPN</b>\n\n"
            "Добро пожаловать!\n\n"
            "Система подключения находится в разработке. 🌌\n\n"
            "Мы готовим для вас:\n"
            "⚡ Быстрое подключение\n"
            "🌍 Серверы в разных странах\n"
            "🔒 Защиту соединения",
            parse_mode="HTML", reply_markup=main_keyboard(),
        )
    elif action == "servers":
        await callback.message.answer("🌍 Выбери подходящую локацию:", reply_markup=servers_keyboard())
    elif action == "profile":
        u = callback.from_user
        await register_user(u.id, u.username, u.first_name or "")
        user = await get_user(u.id)
        if not user:
            await callback.message.answer("Не удалось загрузить профиль. Попробуй ещё раз.", reply_markup=main_keyboard())
            return
        username = f"@{escape(user['username'])}" if user.get("username") else "не указан"
        status = "Активна" if user.get("subscription_active") else "Не активна"
        await callback.message.answer(
            "👤 <b>Мой профиль</b>\n\n"
            f"🆔 ID: <code>{user['user_id']}</code>\n"
            f"Имя: {escape(user.get('first_name') or '—')}\n"
            f"Username: {username}\n"
            f"📅 Дата регистрации: {escape(user['registered_at'])}\n"
            f"💳 Подписка: {status}",
            parse_mode="HTML", reply_markup=main_keyboard(),
        )
    elif action == "buy":
        await callback.message.answer(
            "💳 <b>Подписки Lumi VPN</b>\n\n"
            "Выбери подходящий тариф и получи доступ к возможностям Lumi VPN!\n\n"
            "⚡ Высокая скорость соединения\n"
            "📱 Возможность подключить до 3-х устройств\n"
            "🔥 Удобный и простой интерфейс",
            parse_mode="HTML", reply_markup=main_keyboard(),
        )
    elif action == "trial":
        await callback.message.answer(
            "🎁 <b>Попробуй Lumi VPN бесплатно!</b>\n\n"
            "Мы хотим, чтобы ты познакомился с нашим сервисом.\n\n"
            "⚡ Быстрое подключение\n"
            "🥷 Обход глушилок\n"
            "🔐 Безопасность соединения\n\n"
            "Следи за обновлениями в нашем новостном канале!",
            parse_mode="HTML", reply_markup=main_keyboard(),
        )
    elif action == "support":
        await callback.message.answer(
            "🆘 <b>Служба поддержки Lumi VPN</b>\n\n"
            "Возникли проблемы или есть вопросы? Отпиши сюда: @delovoi_ka\n\n"
            "📌 Мы готовы помочь, если:\n"
            "• Не получается подключиться\n• Возникли проблемы с подпиской\n"
            "• Не работает сервер\n• Есть предложения по улучшению",
            parse_mode="HTML", reply_markup=main_keyboard(),
        )
    elif action == "channel":
        await callback.message.answer(
            "📢 <b>Новости Lumi VPN</b>\n\n"
            "Подписывайся на наш официальный канал!\n\n"
            "https://t.me/lumivpn1\n\n"
            "Там ты найдёшь:\n\n🚀 Новости и обновления\n"
            "🌍 Информацию о новых серверах\n⚡️ Улучшения скорости\n"
            "🎁 Акции и специальные предложения\n\n💜 Будь частью Lumi VPN!",
            parse_mode="HTML", reply_markup=main_keyboard(), disable_web_page_preview=True,
        )


@dp.message(Command("id"))
async def show_id(message: Message):
    await message.answer(
        f"Твой Telegram ID: <code>{message.from_user.id}</code>",
        parse_mode="HTML",
    )


@dp.message(F.text == "👤 Мой профиль")
async def profile(message: Message):
    user_from_message = message.from_user
    if user_from_message is None or await user_is_blocked(user_from_message.id):
        return

    await register_user(
        user_from_message.id,
        user_from_message.username,
        user_from_message.first_name or "",
    )
    user = await get_user(user_from_message.id)
    if not user:
        await message.answer("Не удалось загрузить профиль. Попробуй ещё раз.")
        return

    username = f"@{escape(user['username'])}" if user.get("username") else "не указан"
    status = "Активна" if user.get("subscription_active") else "Не активна"
    await message.answer(
        "👤 <b>Мой профиль</b>\n\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"Имя: {escape(user.get('first_name') or '—')}\n"
        f"Username: {username}\n"
        f"📅 Дата регистрации: {escape(user['registered_at'])}\n"
        f"💳 Подписка: {status}",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "🌍 Выбрать сервер")
async def choose_server(message: Message):
    if await user_is_blocked(message.from_user.id):
        return
    await message.answer(
        "🌍 Выбери подходящую локацию:",
        reply_markup=servers_keyboard(),
    )


@dp.callback_query(F.data.startswith("server:"))
async def server_selected(callback: CallbackQuery):
    names = {
        "nl": "Нидерланды",
        "de": "Германия",
        "fi": "Финляндия",
        "us": "США",
    }
    code = callback.data.split(":", 1)[1]
    await callback.answer()
    await callback.message.answer(
        f"🌍 Выбрана локация: {names.get(code, 'неизвестно')}\n\n"
        "Настройка подключения для этой локации пока недоступна. Попробуй позже или обратись в поддержку.",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "🔑 Подключить VPN")
async def connect(message: Message):
    if await user_is_blocked(message.from_user.id):
        return
    await message.answer(
        "🔑 <b>Подключение Lumi VPN</b>\n\n"
        "Добро пожаловать!\n\n"
        "Система подключения находится в разработке. 🌌\n\n"
        "Мы готовим для вас:\n"
        "⚡ Быстрое подключение\n"
        "🌍 Серверы в разных странах\n"
        "🔒 Защиту соединения",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "💳 Купить подписку")
async def buy(message: Message):
    if await user_is_blocked(message.from_user.id):
        return
    await message.answer(
        "💳 <b>Подписки Lumi VPN</b>\n\n"
        "Выбери подходящий тариф и получи доступ к возможностям Lumi VPN!\n\n"
        "⚡ Высокая скорость соединения\n"
        "📱 Возможность подключить до 3-х устройств\n"
        "🔥 Удобный и простой интерфейс",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "🎁 Пробный период")
async def trial(message: Message):
    if await user_is_blocked(message.from_user.id):
        return
    await message.answer(
        "🎁 <b>Попробуй Lumi VPN бесплатно!</b>\n\n"
        "Мы хотим, чтобы ты познакомился с нашим сервисом.\n\n"
        "⚡ Быстрое подключение\n"
        "🥷 Обход глушилок\n"
        "🔐 Безопасность соединения\n\n"
        "Следи за обновлениями в нашем новостном канале!",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "🆘 Поддержка")
async def support(message: Message):
    if await user_is_blocked(message.from_user.id):
        return
    await message.answer(
        "🆘 <b>Служба поддержки Lumi VPN</b>\n\n"
        "Возникли проблемы или есть вопросы? Отпиши сюда: @delovoi_ka\n\n"
        "📌 Мы готовы помочь, если:\n"
        "• Не получается подключиться\n"
        "• Возникли проблемы с подпиской\n"
        "• Не работает сервер\n"
        "• Есть предложения по улучшению",
        parse_mode="HTML",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "📢 Наш канал")
async def channel(message: Message):
    if await user_is_blocked(message.from_user.id):
        return
    await message.answer(
        "📢 <b>Новости Lumi VPN</b>\n\n"
        "Подписывайся на наш официальный канал!\n\n"
        "https://t.me/lumivpn1\n\n"
        "Там ты найдёшь:\n\n"
        "🚀 Новости и обновления\n"
        "🌍 Информацию о новых серверах\n"
        "⚡️ Улучшения скорости\n"
        "🎁 Акции и специальные предложения\n\n"
        "💜 Будь частью Lumi VPN!",
        reply_markup=main_keyboard(),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@dp.message(Command("admin"))
async def admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Нет доступа.")
        return
    await message.answer("Панель администратора", reply_markup=admin_keyboard())


@dp.callback_query(F.data.startswith("adm:"))
async def admin_actions(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    action = callback.data.split(":", 1)[1]
    await callback.answer()

    if action == "stats":
        await callback.message.answer(f"Всего пользователей: {await count_users()}")
    elif action == "users":
        rows = await list_users(20)
        if not rows:
            await callback.message.answer("Пользователей пока нет.")
            return
        lines = ["Последние 20 пользователей:"]
        for row in rows:
            username = f"@{escape(row['username'])}" if row.get("username") else "без username"
            lines.append(
                f"<code>{row['user_id']}</code> — {username} — {escape(row['registered_at'])}"
            )
        await callback.message.answer("\n".join(lines), parse_mode="HTML")
    elif action in ("block", "unblock"):
        await callback.message.answer(
            "Используй команды:\n/block ID — заблокировать\n/unblock ID — разблокировать"
        )
    elif action == "broadcast":
        await callback.message.answer(
            "Отправь сообщение командой:\n/broadcast Текст сообщения"
        )


@dp.message(Command("block"))
async def block_user(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /block TELEGRAM_ID")
        return
    await set_blocked(int(parts[1]), True)
    await message.answer("Пользователь заблокирован, если он есть в базе.")


@dp.message(Command("unblock"))
async def unblock_user(message: Message):
    if not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /unblock TELEGRAM_ID")
        return
    await set_blocked(int(parts[1]), False)
    await message.answer("Пользователь разблокирован, если он есть в базе.")


@dp.message(Command("broadcast"))
async def broadcast(message: Message):
    if not is_admin(message.from_user.id):
        return
    text = (message.text or "").partition(" ")[2].strip()
    if not text:
        await message.answer("Формат: /broadcast Текст сообщения")
        return

    user_ids = await get_user_ids()
    sent = 0
    failed = 0
    for user_id in user_ids:
        try:
            if not await user_is_blocked(user_id):
                await bot.send_message(user_id, text)
                sent += 1
        except Exception:
            failed += 1

    await message.answer(
        f"Рассылка завершена.\nОтправлено: {sent}\nНе доставлено: {failed}"
    )


async def main():
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
