import asyncio
import os
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    FSInputFile,
    InputMediaPhoto,
    ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

from legal_texts import get_document_chunks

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

# Все значки меню — единый набор символов в фиолетовой стилистике.
# Telegram не позволяет задавать цвет обычным кнопкам; это именно символы-глифы.

def main_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="🔑 Твоя подписка", callback_data="menu:connect")
    kb.button(text="👤 Твой профиль", callback_data="menu:profile")
    kb.button(text="💳 Купить подписку", callback_data="menu:buy")
    kb.button(text="🎁 Lumi VPN — бесплатно", callback_data="menu:trial")
    kb.button(text="💬 Поддержка", callback_data="menu:support")
    kb.button(text="📢 Новостной канал", callback_data="menu:channel")
    kb.button(text="ℹ️ О сервисе", callback_data="menu:about")
    kb.adjust(1, 2, 1, 2, 1)
    return kb.as_markup()


def about_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="🔒 Политика конфиденциальности", callback_data="legal:privacy")
    kb.button(text="📄 Пользовательское соглашение", callback_data="legal:terms")
    kb.button(text="🏠 В главное меню", callback_data="menu:home")
    kb.adjust(1)
    return kb.as_markup()


def legal_end_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="ℹ️ О сервисе", callback_data="menu:about")
    kb.button(text="🏠 В главное меню", callback_data="menu:home")
    kb.adjust(1)
    return kb.as_markup()


def back_keyboard():
    """Одна кнопка возврата в главное меню для всех внутренних экранов."""
    kb = InlineKeyboardBuilder()
    kb.button(text="🏠 В главное меню", callback_data="menu:home")
    return kb.as_markup()


def admin_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Статистика", callback_data="adm:stats")
    kb.button(text="👥 Пользователи", callback_data="adm:users")
    kb.button(text="📣 Рассылка", callback_data="adm:broadcast")
    kb.button(text="🚫 Заблокировать", callback_data="adm:block")
    kb.button(text="✅ Разблокировать", callback_data="adm:unblock")
    kb.adjust(2, 1, 2)
    return kb.as_markup()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def user_is_blocked(user_id: int) -> bool:
    return await is_blocked(user_id)


def welcome_caption() -> str:
    return (
        "<b>LUMI VPN</b>\n\n"
        "У других загрузка, у тебя все открывается, включил и забыл\n\n"
        "Выбери раздел ниже 👇"
    )


BANNERS_DIR = os.path.join(BASE_DIR, "banners")
# Кэш file_id, чтобы не загружать картинку заново при каждом нажатии.
_banner_cache = {}


# Имена файлов, под которыми баннер может лежать (в папке banners/ или рядом с bot.py).
BANNER_FILES = {
    "connect": ["connect.png", "01_connect_vpn.png"],
    "profile": ["profile.png", "03_profile.png"],
    "buy": ["buy.png", "04_subscription.png"],
    "trial": ["trial.png", "05_trial_period.png"],
    "support": ["support.png", "06_support.png"],
    "channel": ["channel.png", "07_channel.png"],
}


def find_banner(name: str):
    for filename in BANNER_FILES.get(name, []):
        for folder in (BANNERS_DIR, BASE_DIR):
            path = os.path.join(folder, filename)
            if os.path.isfile(path):
                return path
    return None


def banner_for(callback: CallbackQuery):
    """Баннер раздела; если файла нет, берётся общий lumi_banner.png."""
    data = callback.data or ""
    kind, _, value = data.partition(":")
    if kind == "menu" and value not in ("home", ""):
        name = value
    else:
        name = None

    if name:
        path = find_banner(name)
        if path:
            return path
        if name in BANNER_FILES:
            print(f"[banner] не найден баннер раздела '{name}', показываю общий", flush=True)
    return BANNER_PATH if os.path.isfile(BANNER_PATH) else None


async def update_menu_message(callback: CallbackQuery, text: str, markup=None):
    """Заменяет текущий экран целиком: картинка + текст + кнопки.
    Старые кнопки главного меню пропадают, вместо них кнопки нового экрана."""
    message = callback.message
    if message is None or not text.strip():
        return

    banner = banner_for(callback)

    try:
        if message.photo and banner:
            media_src = _banner_cache.get(banner) or FSInputFile(banner)
            result = await message.edit_media(
                media=InputMediaPhoto(
                    media=media_src,
                    caption=text,
                    parse_mode="HTML",
                ),
                reply_markup=markup,
            )
            if isinstance(result, Message) and result.photo:
                _banner_cache[banner] = result.photo[-1].file_id
        elif message.photo:
            await message.edit_caption(
                caption=text,
                reply_markup=markup,
                parse_mode="HTML",
            )
        elif banner:
            # Текущее сообщение без картинки (например, текст документа):
            # заменяем его экраном с баннером.
            try:
                await message.delete()
            except TelegramBadRequest:
                pass
            await message.answer_photo(
                photo=_banner_cache.get(banner) or FSInputFile(banner),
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
        if "message is not modified" in str(exc).lower():
            return
        # Резерв: удаляем старое сообщение (вместе с его кнопками)
        # и отправляем экран заново, чтобы старое меню не оставалось в чате.
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        if banner:
            await message.answer_photo(
                photo=_banner_cache.get(banner) or FSInputFile(banner),
                caption=text,
                reply_markup=markup,
                parse_mode="HTML",
            )
        else:
            await message.answer(
                text,
                reply_markup=markup,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )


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
        await update_menu_message(callback, welcome_caption(), main_keyboard())

    elif action == "connect":
        await update_menu_message(
            callback,
            "<b>Твоя подписка</b>\n\n"
            "Твой ключ со всеми возможностями нашего сервиса👇",
            back_keyboard(),
        )

    elif action == "profile":
        await register_user(user.id, user.username, user.first_name or "")
        profile = await get_user(user.id)
        if not profile:
            await update_menu_message(
                callback,
                "♙ <b>Твой профиль</b>\n\nНе удалось загрузить профиль. Попробуй ещё раз.",
                back_keyboard(),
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
        )

    elif action == "buy":
        await update_menu_message(
            callback,
            "<b>Купить подписку</b>\n\n"
            "Твои тарифы 👇",
            back_keyboard(),
        )

    elif action == "trial":
        await update_menu_message(
            callback,
            "<b>Lumi VPN — бесплатно</b>\n\n"
            "Протестируй наш сервис абсолютно бесплатно на 3 дня 👇",
            back_keyboard(),
        )

    elif action == "support":
        await update_menu_message(
            callback,
            "<b>Поддержка</b>\n\n"
            "Поможем при проблемах и курьезных ситуациях, пиши сюда 👇\n\n"
            "@houmeone",
            back_keyboard(),
        )

    elif action == "about":
        await update_menu_message(
            callback,
            "<b>О сервисе</b>\n\n"
            "Документы Lumi VPN 👇",
            about_keyboard(),
        )

    elif action == "channel":
        await update_menu_message(
            callback,
            "<b>Новостной канал</b>\n\n"
            "Все о нашем сервисе, и даже больше, подписывайся чтоб ничего не пропустить👇\n\n"
            "https://t.me/lumivpn1",
            back_keyboard(),
        )

    else:
        await update_menu_message(callback, welcome_caption(), main_keyboard())


@dp.callback_query(F.data.startswith("legal:"))
async def legal_documents(callback: CallbackQuery):
    if await user_is_blocked(callback.from_user.id):
        await callback.answer("Доступ ограничен", show_alert=True)
        return

    kind = callback.data.split(":", 1)[1]
    if kind not in ("privacy", "terms"):
        await callback.answer()
        return
    await callback.answer()

    chunks = get_document_chunks(kind)
    for i, chunk in enumerate(chunks):
        last = i == len(chunks) - 1
        await callback.message.answer(
            chunk,
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=legal_end_keyboard() if last else None,
        )


@dp.message(Command("id"))
async def show_id(message: Message):
    if message.from_user is not None:
        await message.answer(
            f"Твой Telegram ID: <code>{message.from_user.id}</code>",
            parse_mode="HTML",
        )


@dp.message(Command("banners"))
async def banners_debug(message: Message):
    if message.from_user is None or not is_admin(message.from_user.id):
        await message.answer("Нет доступа. Свой ID можно узнать командой /id и добавить в ADMIN_IDS.")
        return

    lines = [f"Папка бота: {BASE_DIR}", ""]
    lines.append(f"lumi_banner.png: {'есть' if os.path.isfile(BANNER_PATH) else 'НЕТ'}")
    for name in BANNER_FILES:
        path = find_banner(name)
        lines.append(f"{name}: {os.path.relpath(path, BASE_DIR) if path else 'НЕ НАЙДЕН'}")

    try:
        lines.append("")
        lines.append("Файлы в папке бота: " + ", ".join(sorted(os.listdir(BASE_DIR))))
        if os.path.isdir(BANNERS_DIR):
            lines.append("Файлы в banners/: " + ", ".join(sorted(os.listdir(BANNERS_DIR))))
        else:
            lines.append("Папки banners/ нет")
    except OSError as exc:
        lines.append(f"Ошибка чтения папки: {exc}")

    await message.answer(escape("\n".join(lines)), parse_mode="HTML")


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
    print(f"[banner] BASE_DIR = {BASE_DIR}", flush=True)
    print(f"[banner] lumi_banner.png: {'есть' if os.path.isfile(BANNER_PATH) else 'НЕТ'}", flush=True)
    for _name in BANNER_FILES:
        _path = find_banner(_name)
        print(f"[banner] {_name}: {_path or 'НЕ НАЙДЕН'}", flush=True)
    # Запускаем только polling; не запускайте второй экземпляр этого же бота.
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
