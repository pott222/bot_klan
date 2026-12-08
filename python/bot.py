"""Telegram-бот с расписанием колледжа ВГППК.

Бот постоянно проверяет страницу расписания группы, хранит последнюю версию
в памяти, по кнопкам отдаёт расписание на нужный день и присылает уведомление,
когда в расписании что-то поменялось.
"""

import asyncio
import html
import json
import logging
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F, Router, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from dotenv import load_dotenv

import schedule as sch

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
SCHEDULE_URL = os.getenv("SCHEDULE_URL", "https://rasp.vgppk.ru/cg198.htm")
CHECK_INTERVAL_MIN = float(os.getenv("CHECK_INTERVAL_MIN", "10"))
TZ = ZoneInfo(os.getenv("TIMEZONE", "Europe/Moscow"))
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
SUBSCRIBERS_FILE = DATA_DIR / "subscribers.json"

log = logging.getLogger("schedule-bot")
router = Router()


# ---------------------------------------------------------------- состояние


class State:
    schedule: sch.Schedule | None = None
    fetched_at: datetime | None = None
    last_error: str | None = None
    subscribers: set[int] = set()


state = State()


def load_subscribers() -> None:
    try:
        state.subscribers = set(json.loads(SUBSCRIBERS_FILE.read_text("utf-8")))
    except FileNotFoundError:
        state.subscribers = set()
    except (ValueError, OSError) as e:
        log.warning("Не удалось прочитать %s: %s", SUBSCRIBERS_FILE, e)
        state.subscribers = set()


def save_subscribers() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SUBSCRIBERS_FILE.write_text(json.dumps(sorted(state.subscribers)), "utf-8")


def now() -> datetime:
    return datetime.now(TZ)


def today() -> date:
    return now().date()


# ---------------------------------------------------------------- клавиатура

BTN_TODAY = "📍 Сегодня"
BTN_TOMORROW = "⏭ Завтра"
BTN_WEEK = "🗓 Эта неделя"
BTN_NEXT_WEEK = "➡️ След. неделя"
BTN_NOTIFY = "🔔 Уведомления"
DAY_BUTTONS = {name: i for i, name in enumerate(sch.WEEKDAYS_SHORT[:6])}


def main_keyboard() -> types.ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text=BTN_TODAY)
    kb.button(text=BTN_TOMORROW)
    for name in DAY_BUTTONS:
        kb.button(text=name)
    kb.button(text=BTN_WEEK)
    kb.button(text=BTN_NEXT_WEEK)
    kb.button(text=BTN_NOTIFY)
    kb.adjust(2, 6, 2, 1)
    return kb.as_markup(resize_keyboard=True, input_field_placeholder="Выбери день")


# ---------------------------------------------------------------- ответы


async def send_days(message: types.Message, days: list[sch.Day], empty_text: str) -> None:
    if state.schedule is None:
        text = "⏳ Расписание ещё загружается, попробуй через минуту."
        if state.last_error:
            text += f"\n\n<i>Ошибка: {html.escape(state.last_error)}</i>"
        await message.answer(text, reply_markup=main_keyboard())
        return
    text = sch.format_days(days, today()) if days else empty_text
    text += sch.format_footer(state.schedule, state.fetched_at)
    await message.answer(text, reply_markup=main_keyboard())


def day_or_empty(target: date) -> list[sch.Day]:
    if state.schedule is None:
        return []
    d = sch.find_day(state.schedule, target)
    return [d] if d else []


@router.message(CommandStart())
async def cmd_start(message: types.Message) -> None:
    state.subscribers.add(message.chat.id)
    save_subscribers()
    group = html.escape(state.schedule.group) if state.schedule else "…"
    await message.answer(
        f"👋 Привет! Я слежу за расписанием группы <b>{group}</b>.\n\n"
        f"Жми кнопки снизу, чтобы посмотреть пары на нужный день.\n"
        f"Сайт я проверяю каждые {CHECK_INTERVAL_MIN:g} мин и сам напишу, "
        f"если расписание поменяется 🔔\n\n"
        f"Команды: /today /tomorrow /week /next /notify",
        reply_markup=main_keyboard(),
    )


@router.message(Command("today"))
@router.message(F.text == BTN_TODAY)
async def show_today(message: types.Message) -> None:
    await send_days(message, day_or_empty(today()), "🤷 На сегодня в расписании ничего нет.")


@router.message(Command("tomorrow"))
@router.message(F.text == BTN_TOMORROW)
async def show_tomorrow(message: types.Message) -> None:
    await send_days(
        message, day_or_empty(today() + timedelta(days=1)), "🤷 На завтра в расписании ничего нет."
    )


@router.message(Command("week"))
@router.message(F.text == BTN_WEEK)
async def show_week(message: types.Message) -> None:
    days = sch.week_days(state.schedule, today()) if state.schedule else []
    await send_days(message, days, "🤷 На эту неделю расписания на сайте нет.")


@router.message(Command("next"))
@router.message(F.text == BTN_NEXT_WEEK)
async def show_next_week(message: types.Message) -> None:
    days = sch.week_days(state.schedule, today(), offset_weeks=1) if state.schedule else []
    await send_days(message, days, "🤷 Расписание на следующую неделю ещё не выложили.")


@router.message(F.text.in_(DAY_BUTTONS))
async def show_weekday(message: types.Message) -> None:
    wd = DAY_BUTTONS[message.text]
    d = sch.nearest_weekday(state.schedule, wd, today()) if state.schedule else None
    await send_days(message, [d] if d else [], "🤷 На этот день расписания нет.")


@router.message(Command("notify"))
@router.message(F.text == BTN_NOTIFY)
async def toggle_notify(message: types.Message) -> None:
    chat_id = message.chat.id
    if chat_id in state.subscribers:
        state.subscribers.discard(chat_id)
        text = "🔕 Уведомления об изменениях выключены."
    else:
        state.subscribers.add(chat_id)
        text = "🔔 Уведомления включены — напишу, как только расписание поменяется."
    save_subscribers()
    await message.answer(text, reply_markup=main_keyboard())


# ---------------------------------------------------------------- фоновая проверка


async def refresh() -> list[sch.Day]:
    """Скачивает расписание, возвращает изменившиеся дни."""
    page = await sch.fetch_html(SCHEDULE_URL)
    new = sch.parse_schedule(page)
    old = state.schedule
    state.schedule = new
    state.fetched_at = now()
    state.last_error = None
    if old is None:
        return []
    return sch.diff_days(old, new, today())


async def notify(bot: Bot, changed: list[sch.Day]) -> None:
    text = "⚠️ <b>Расписание изменилось!</b>\n\n" + sch.format_days(changed, today())
    for chat_id in list(state.subscribers):
        try:
            await bot.send_message(chat_id, text)
        except Exception as e:  # пользователь заблокировал бота и т.п.
            log.warning("Не удалось отправить %s: %s", chat_id, e)
        await asyncio.sleep(0.05)


async def watcher(bot: Bot) -> None:
    while True:
        try:
            changed = await refresh()
            log.info(
                "Расписание обновлено: %d дн., изменений: %d",
                len(state.schedule.days),
                len(changed),
            )
            if changed:
                await notify(bot, changed)
        except Exception as e:
            state.last_error = str(e) or type(e).__name__
            log.exception("Ошибка при обновлении расписания")
        await asyncio.sleep(CHECK_INTERVAL_MIN * 60)


# ---------------------------------------------------------------- запуск


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not BOT_TOKEN:
        raise SystemExit("Укажи BOT_TOKEN в файле .env")
    load_subscribers()

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)

    await bot.set_my_commands([
        types.BotCommand(command="today", description="Пары на сегодня"),
        types.BotCommand(command="tomorrow", description="Пары на завтра"),
        types.BotCommand(command="week", description="Вся эта неделя"),
        types.BotCommand(command="next", description="Следующая неделя"),
        types.BotCommand(command="notify", description="Вкл/выкл уведомления"),
    ])

    task = asyncio.create_task(watcher(bot))
    log.info("Бот запущен, слежу за %s", SCHEDULE_URL)
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
