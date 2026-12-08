"""Загрузка, разбор и форматирование расписания с rasp.vgppk.ru."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import date, datetime

import aiohttp
from bs4 import BeautifulSoup

WEEKDAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
WEEKDAYS_FULL = [
    "Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье",
]
PAIR_EMOJI = ["0️⃣", "1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]

_DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_WEEK_RE = re.compile(r"(Пн|Вт|Ср|Чт|Пт|Сб|Вс)(?:-(\d))?")


@dataclass(frozen=True)
class Lesson:
    subject: str
    room: str = ""
    teacher: str = ""
    subgroup: int | None = None  # None — вся группа, 1/2 — подгруппа


@dataclass(frozen=True)
class Pair:
    number: int
    lessons: tuple[Lesson, ...]


@dataclass
class Day:
    weekday: int  # 0 = понедельник
    date: date | None = None
    week: int | None = None  # номер недели в двухнедельном цикле
    pairs: list[Pair] = field(default_factory=list)

    def key(self) -> tuple:
        """То, по чему сравниваем дни при поиске изменений."""
        return tuple((p.number, p.lessons) for p in self.pairs)


@dataclass
class Schedule:
    group: str
    days: list[Day]
    updated: str = ""  # строка «Обновлено: …» с сайта

    def by_date(self) -> dict[date, Day]:
        return {d.date: d for d in self.days if d.date}


# ---------------------------------------------------------------- загрузка


async def fetch_html(url: str, session: aiohttp.ClientSession | None = None) -> str:
    """Скачивает страницу и правильно декодирует (сайт отдаёт windows-1251)."""
    own = session is None
    if own:
        session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            headers={"User-Agent": "Mozilla/5.0 (schedule-bot)"},
        )
    try:
        async with session.get(url) as resp:
            resp.raise_for_status()
            raw = await resp.read()
            charset = resp.charset
    finally:
        if own:
            await session.close()
    return decode_html(raw, charset)


def decode_html(raw: bytes, charset: str | None = None) -> str:
    if not charset:
        m = re.search(rb"charset=[\"']?([\w-]+)", raw[:2048], re.I)
        charset = m.group(1).decode() if m else "windows-1251"
    try:
        return raw.decode(charset)
    except (LookupError, UnicodeDecodeError):
        return raw.decode("windows-1251", errors="replace")


# ---------------------------------------------------------------- разбор


def _clean(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").split())


def _parse_cell(cell, subgroup: int | None) -> list[Lesson]:
    subjects = cell.select("a.z1")
    if not subjects:
        text = _clean(cell.get_text(" "))
        return [Lesson(subject=text, subgroup=subgroup)] if text else []
    rooms = cell.select("a.z2")
    teachers = cell.select("a.z3")
    lessons = []
    for i, subj in enumerate(subjects):
        lessons.append(
            Lesson(
                subject=_clean(subj.get_text()),
                room=_clean(rooms[i].get_text()) if i < len(rooms) else "",
                teacher=_clean(teachers[i].get_text()) if i < len(teachers) else "",
                subgroup=subgroup,
            )
        )
    return lessons


def parse_schedule(page: str) -> Schedule:
    soup = BeautifulSoup(page, "html.parser")

    h1 = soup.find("h1", string=re.compile("Группа"))
    group = _clean(h1.get_text()).split(":", 1)[-1].strip() if h1 else ""

    table = soup.find("table", class_="inf")
    if table is None:
        raise ValueError("На странице не найдена таблица расписания")

    days: list[Day] = []
    current: Day | None = None

    for row in table.find_all("tr"):
        cells = row.find_all("td", recursive=False)
        if not cells:
            continue

        # Новая строка дня: первая ячейка с rowspan ("07.12.2026 Пн-1" или "Пн")
        if cells[0].has_attr("rowspan") and "hd" in cells[0].get("class", []):
            label = _clean(cells[0].get_text(" "))
            wd = _WEEK_RE.search(label)
            if not wd:
                continue
            dm = _DATE_RE.search(label)
            current = Day(
                weekday=WEEKDAYS_SHORT.index(wd.group(1)),
                date=date(int(dm.group(3)), int(dm.group(2)), int(dm.group(1))) if dm else None,
                week=int(wd.group(2)) if wd.group(2) else None,
            )
            days.append(current)
            cells = cells[1:]

        if current is None or not cells:
            continue
        num_text = _clean(cells[0].get_text())
        if not num_text.isdigit() or "hd" not in cells[0].get("class", []):
            continue

        lesson_cells = cells[1:]
        split = len(lesson_cells) > 1  # две ячейки = занятие по подгруппам
        lessons: list[Lesson] = []
        for idx, cell in enumerate(lesson_cells, start=1):
            lessons.extend(_parse_cell(cell, idx if split else None))
        if lessons:
            current.pairs.append(Pair(number=int(num_text), lessons=tuple(lessons)))

    updated = ""
    ref = soup.find(class_="ref")
    if ref:
        updated = _clean(ref.get_text())

    if not days:
        raise ValueError("Не удалось найти ни одного дня в расписании")
    return Schedule(group=group, days=days, updated=updated)


# ---------------------------------------------------------------- поиск дней


def find_day(schedule: Schedule, target: date) -> Day | None:
    return schedule.by_date().get(target)


def nearest_weekday(schedule: Schedule, weekday: int, today: date) -> Day | None:
    """Ближайший (сегодня или позже) день с нужным днём недели."""
    dated = sorted((d for d in schedule.days if d.date), key=lambda d: d.date)
    for d in dated:
        if d.weekday == weekday and d.date >= today:
            return d
    for d in reversed(dated):  # в расписании только прошедшие — покажем последний
        if d.weekday == weekday:
            return d
    for d in schedule.days:  # плановое расписание без дат
        if d.weekday == weekday:
            return d
    return None


def week_days(schedule: Schedule, today: date, offset_weeks: int = 0) -> list[Day]:
    """Дни календарной недели (пн–сб), в которую входит today (+ смещение)."""
    monday = date.fromordinal(today.toordinal() - today.weekday() + 7 * offset_weeks)
    by_date = schedule.by_date()
    result = []
    for i in range(6):
        d = by_date.get(date.fromordinal(monday.toordinal() + i))
        if d:
            result.append(d)
    return result


def diff_days(old: Schedule, new: Schedule, today: date) -> list[Day]:
    """Дни (сегодня и позже), у которых поменялись пары."""
    old_by = old.by_date()
    changed = []
    for d in new.days:
        if d.date is None or d.date < today:
            continue
        prev = old_by.get(d.date)
        if prev is not None and prev.key() != d.key():
            changed.append(d)
    return changed


# ---------------------------------------------------------------- формат


def format_day(day: Day, today: date | None = None) -> str:
    title = WEEKDAYS_FULL[day.weekday]
    if day.date:
        title += f", {day.date:%d.%m}"
    tags = []
    if day.week:
        tags.append(f"неделя {day.week}")
    if today and day.date:
        delta = (day.date - today).days
        if delta == 0:
            tags.append("сегодня")
        elif delta == 1:
            tags.append("завтра")
    head = f"📅 <b>{html.escape(title)}</b>"
    if tags:
        head += f"  <i>· {' · '.join(tags)}</i>"

    if not day.pairs:
        return head + "\n\n🎉 Пар нет — отдыхаем"

    lines = [head, ""]
    for pair in day.pairs:
        emoji = PAIR_EMOJI[pair.number] if pair.number < len(PAIR_EMOJI) else f"{pair.number}."
        for i, les in enumerate(pair.lessons):
            prefix = emoji if i == 0 else "   "
            sub = f" <i>(подгр. {les.subgroup})</i>" if les.subgroup else ""
            lines.append(f"{prefix} <b>{html.escape(les.subject)}</b>{sub}")
            details = []
            if les.room:
                details.append(f"🚪 {html.escape(les.room)}")
            if les.teacher:
                details.append(f"👤 {html.escape(les.teacher)}")
            if details:
                lines.append("      " + "  ·  ".join(details))
    return "\n".join(lines)


def format_days(days: list[Day], today: date | None = None) -> str:
    return "\n\n━━━━━━━━━━━━━━\n\n".join(format_day(d, today) for d in days)


def format_footer(schedule: Schedule, fetched_at: datetime | None) -> str:
    parts = []
    if schedule.updated:
        parts.append(schedule.updated)
    if fetched_at:
        parts.append(f"проверено ботом в {fetched_at:%H:%M}")
    return f"\n\n<i>🔄 {html.escape(' · '.join(parts))}</i>" if parts else ""
