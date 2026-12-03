import asyncio
import os
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, FSInputFile, InputMediaPhoto, ReplyKeyboardRemove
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

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в переменных окружения DADA Cloud.")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BANNER_PATH = os.path.join(BASE_DIR, "lumi_banner.png")
IMAGES_DIR = os.path.join(BASE_DIR, "images")

SECTION_IMAGES = {
    "connect": os.path.join(IMAGES_DIR, "01_connect_vpn.png"),
    "servers": os.path.join(IMAGES_DIR, "02_servers.png"),
    "profile": os.path.join(IMAGES_DIR, "03_profile.png"),
    "buy": os.path.join(IMAGES_DIR, "04_subscription.png"),
    "trial": os.path.join(IMAGES_DIR, "05_trial_period.png"),
    "support": os.path.join(IMAGES_DIR, "06_support.png"),
    "channel": os.path.join(IMAGES_DIR, "07_channel.png"),
}

# Все значки меню — единый набор символов в фиолетовой стилистике.
# Telegram не позволяет задавать цвет обычным кнопкам; это именно символы-глифы.

def main_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="ϟ  Твоя подписка", callback_data="menu:connect")
    kb.button(text="▤  Купить подписку", callback_data="menu:buy")
    kb.button(text="♙  Твой профиль", callback_data="menu:profile")
    kb.button(text="⌘  Поддержка", callback_data="menu:support")
    kb.button(text="✧  Lumi VPN — бесплатно", callback_data="menu:trial")
    kb.button(text="◈  Новостной канал", callback_data="menu:channel")
    kb.adjust(1, 1, 1, 1, 1, 1)
    return kb.as_markup()


def back_keyboard():
    """Одна кнопка возврата в главное меню для всех внутренних экранов."""
    kb = InlineKeyboardBuilder()
    kb.button(text="‹  В главное меню", callback_data="menu:home")
    return kb.as_markup()


def servers_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="◈  Нидерланды", callback_data="server:nl")
    kb.button(text="◈  Германия", callback_data="server:de")
    kb.button(text="◈  Финляндия", callback_data="server:fi")
    kb.button(text="◈  США", callback_data="server:us")
    kb.button(text="‹  Главное меню", callback_data="menu:home")
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def admin_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="▦  Статистика", callback_data="adm:stats")
    kb.button(text="♙  Пользователи", callback_data="adm:users")
    kb.button(text="◉  Рассылка", callback_data="adm:broadcast")
    kb.button(text="⊖  Заблокировать", callback_data="adm:block")
    kb.button(text="⊕  Разблокировать", callback_data="adm:unblock")
    kb.adjust(2, 1, 2)
    return kb.as_markup()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def user_is_blocked(user_id: int) -> bool:
    return await is_blocked(user_id)


def welcome_caption() -> str:
    return (
        "<b>LUMI VPN</b>\n\n"
        "У других загрузка, у тебя всё открывается.\n\n"
        "Включил и забыл.\n\n"
        "Выбери раздел ниже 👇"
    )


async def update_menu_message(
    callback: CallbackQuery,
    text: str,
    markup=None,
    image_path: str | None = None,
):
    """Меняет фото/подпись и клавиатуру в том же сообщении."""
    message = callback.message
    if message is None or not text.strip():
        return

    if image_path and os.path.isfile(image_path):
        try:
            if message.photo:
                await message.edit_media(
                    media=InputMediaPhoto(
                        media=FSInputFile(image_path),
                        caption=text,
                        parse_mode="HTML",
                    ),
                    reply_markup=markup,
                )
            else:
                await message.answer_photo(
                    photo=FSInputFile(image_path),
                    caption=text,
                    reply_markup=markup,
                    parse_mode="HTML",
                )
                try:
                    await message.delete()
                except TelegramBadRequest:
                    pass
            return
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return

    try:
        if message.photo:
            await message.edit_caption(
                caption=text,
                reply_markup=markup,
                parse_mode="HTML",
            )
        else:
            await message.edit_text(
                text=text,
                reply_markup=markup,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            raise


@dp.message(CommandStart())
async def start(message: Message):
    user = message.from_user
    if user is None:
        return

    if await user_is_blocked(user.id):
        await message.answer(
            "Доступ к Lumi VPN ограничен. Если это ошибка, обратись в поддержку."
        )
        return

    await register_user(user.id, user.username, user.first_name or "")

    # Скрывает старую ReplyKeyboard, которая могла остаться у пользователей
    # после предыдущих версий бота. Сообщение сразу удаляется.
    try:
        removal_message = await message.answer(
            "Меню Lumi VPN обновлено.",
            reply_markup=ReplyKeyboardRemove(),
        )
        await removal_message.delete()
    except TelegramBadRequest:
        pass

    caption = welcome_caption()
    if os.path.isfile(BANNER_PATH):
        await message.answer_photo(
            photo=FSInputFile(BANNER_PATH),
            caption=caption,
            reply_markup=main_keyboard(),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            caption,
            reply_markup=main_keyboard(),
            parse_mode="HTML",
        )


@dp.callback_query(F.data.startswith("menu:"))
async def menu_actions(callback: CallbackQuery):
    user = callback.from_user
    if await user_is_blocked(user.id):
        await callback.answer("Доступ ограничен", show_alert=True)
        return

    action = callback.data.split(":", 1)[1]
    await callback.answer()

    if action == "home":
        await update_menu_message(callback, welcome_caption(), main_keyboard(), BANNER_PATH)

    elif action == "connect":
        await update_menu_message(
            callback,
            "ϟ <b>Твоя подписка</b>\n\n"
            "Твой ключ со всеми возможностями нашего сервиса 👇",
            back_keyboard(),
            SECTION_IMAGES["connect"],
        )

    elif action == "servers":
        await update_menu_message(
            callback,
            "◉ <b>Выбор сервера</b>\n\nВыбери подходящую локацию.\n"
            "<i>Список демонстрационный: реальные VPN-конфигурации пока не подключены.</i>",
            servers_keyboard(),
            SECTION_IMAGES["servers"],
        )

    elif action == "profile":
        await register_user(user.id, user.username, user.first_name or "")
        profile = await get_user(user.id)
        if not profile:
            await update_menu_message(
                callback,
                "♙ <b>Мой профиль</b>\n\nНе удалось загрузить профиль. Попробуй ещё раз.",
                back_keyboard(),
                SECTION_IMAGES["profile"],
            )
            return

        username = f"@{escape(profile['username'])}" if profile.get("username") else "не указан"
        status = "Активна (демо)" if profile.get("subscription_active") else "Не активна"
        await update_menu_message(
            callback,
            "♙ <b>Твой профиль</b>\n\n"
            f"⌑ ID: <code>{profile['user_id']}</code>\n"
            f"Имя: {escape(profile.get('first_name') or '—')}\n"
            f"Username: {username}\n"
            f"◷ Дата регистрации: {escape(profile.get('registered_at') or '—')}\n"
            f"▤ Подписка: {status}",
            back_keyboard(),
            SECTION_IMAGES["profile"],
        )

    elif action == "buy":
        await update_menu_message(
            callback,
            "▤ <b>Купить подписку</b>\n\n"
            "Твои тарифы 👇",
            back_keyboard(),
            SECTION_IMAGES["buy"],
        )

    elif action == "trial":
        await update_menu_message(
            callback,
            "✧ <b>Lumi VPN — бесплатно</b>\n\n"
            "Протестируй наш сервис абсолютно бесплатно на 3 дня 👇",
            back_keyboard(),
            SECTION_IMAGES["trial"],
        )

    elif action == "support":
        await update_menu_message(
            callback,
            "⌘ <b>Поддержка</b>\n\n"
            "Поможем при проблемах и курьёзных ситуациях, пиши сюда 👇\n\n"
            "@houmeone",
            back_keyboard(),
            SECTION_IMAGES["support"],
        )

    elif action == "channel":
        await update_menu_message(
            callback,
            "◈ <b>Новостной канал</b>\n\n"
            "Всё о нашем сервисе, и даже больше, подписывайся, чтоб ничего не пропустить 👇\n\n"
            "https://t.me/lumivpn1",
            back_keyboard(),
            SECTION_IMAGES["channel"],
        )

    else:
        await update_menu_message(callback, welcome_caption(), main_keyboard(), BANNER_PATH)


@dp.callback_query(F.data.startswith("server:"))
async def server_selected(callback: CallbackQuery):
    if await user_is_blocked(callback.from_user.id):
        await callback.answer("Доступ ограничен", show_alert=True)
        return

    names = {
        "nl": "Нидерланды",
        "de": "Германия",
        "fi": "Финляндия",
        "us": "США",
    }
    code = callback.data.split(":", 1)[1]
    name = names.get(code)
    await callback.answer()

    if name is None:
        await update_menu_message(
            callback,
            "◉ <b>Сервер не найден</b>\n\nВыбери другую локацию.",
            servers_keyboard(),
        )
        return

    await update_menu_message(
        callback,
        f"◉ <b>Выбран сервер: {name}</b>\n\n"
        "Статус: демонстрационный.\n"
        "Реальное подключение для этой локации пока не настроено.",
        back_keyboard(),
        SECTION_IMAGES["servers"],
    )


@dp.message(Command("id"))
async def show_id(message: Message):
    if message.from_user is not None:
        await message.answer(
            f"Твой Telegram ID: <code>{message.from_user.id}</code>",
            parse_mode="HTML",
        )


@dp.message(Command("admin"))
async def admin(message: Message):
    if message.from_user is None or not is_admin(message.from_user.id):
        await message.answer("Нет доступа.")
        return
    await message.answer(
        "⌘ <b>Панель администратора Lumi VPN</b>",
        reply_markup=admin_keyboard(),
        parse_mode="HTML",
    )


@dp.callback_query(F.data.startswith("adm:"))
async def admin_actions(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    action = callback.data.split(":", 1)[1]
    await callback.answer()

    if action == "stats":
        await callback.message.answer(
            f"▦ <b>Статистика Lumi VPN</b>\n\nВсего пользователей: <b>{await count_users()}</b>",
            parse_mode="HTML",
        )
    elif action == "users":
        rows = await list_users(20)
        if not rows:
            await callback.message.answer("♙ Пользователей пока нет.")
            return
        lines = ["♙ <b>Последние 20 пользователей</b>"]
        for row in rows:
            username = f"@{escape(row['username'])}" if row.get("username") else "без username"
            lines.append(
                f"<code>{row['user_id']}</code> — {username} — {escape(row['registered_at'])}"
            )
        await callback.message.answer("\n".join(lines), parse_mode="HTML")
    elif action == "block":
        await callback.message.answer("Отправь команду:\n/block ID — заблокировать")
    elif action == "unblock":
        await callback.message.answer("Отправь команду:\n/unblock ID — разблокировать")
    elif action == "broadcast":
        await callback.message.answer("Отправь команду:\n/broadcast Текст сообщения")
    else:
        await callback.message.answer("Неизвестное действие панели администратора.")


@dp.message(Command("block"))
async def block_user(message: Message):
    if message.from_user is None or not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /block TELEGRAM_ID")
        return
    await set_blocked(int(parts[1]), True)
    await message.answer("Пользователь заблокирован, если он есть в базе.")


@dp.message(Command("unblock"))
async def unblock_user(message: Message):
    if message.from_user is None or not is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /unblock TELEGRAM_ID")
        return
    await set_blocked(int(parts[1]), False)
    await message.answer("Пользователь разблокирован, если он есть в базе.")


@dp.message(Command("broadcast"))
async def broadcast(message: Message):
    if message.from_user is None or not is_admin(message.from_user.id):
        return
    broadcast_text = (message.text or "").partition(" ")[2].strip()
    if not broadcast_text:
        await message.answer("Формат: /broadcast Текст сообщения")
        return

    user_ids = await get_user_ids()
    sent = 0
    failed = 0
    for user_id in user_ids:
        try:
            if not await user_is_blocked(user_id):
                await bot.send_message(user_id, broadcast_text)
                sent += 1
        except Exception:
            failed += 1

    await message.answer(
        f"Рассылка завершена.\nОтправлено: {sent}\nНе доставлено: {failed}"
    )


async def main():
    await init_db()
    # Запускаем только polling; не запускайте второй экземпляр этого же бота.
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
