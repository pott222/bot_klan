import dataclasses
from datetime import date
from pathlib import Path

import schedule as sch

FIX = Path(__file__).parent / "fixtures"


def load(name: str) -> sch.Schedule:
    return sch.parse_schedule((FIX / name).read_text("utf-8"))


def test_parses_actual_two_weeks():
    s = load("cg198.htm")
    assert s.group == "832"
    assert len(s.days) == 14
    assert s.days[0].date == date(2026, 12, 7)
    assert s.days[0].weekday == 0 and s.days[0].week == 1
    assert s.days[-1].date == date(2026, 12, 20) and s.days[-1].week == 2
    assert "Обновлено" in s.updated


def test_monday_pairs():
    mon = load("cg198.htm").days[0]
    assert [p.number for p in mon.pairs] == [1, 2, 3, 4, 5]
    first = mon.pairs[0].lessons[0]
    assert first == sch.Lesson("ТОСВТ", "132", "Чирков А.А.")


def test_weekend_is_empty():
    s = load("cg198.htm")
    sunday = sch.find_day(s, date(2026, 12, 13))
    assert sunday.weekday == 6 and sunday.pairs == []
    assert "Пар нет" in sch.format_day(sunday)


def test_base_schedule_without_dates():
    s = load("bg198.htm")
    assert len(s.days) == 14
    assert all(d.date is None for d in s.days)
    assert s.days[0].pairs[0].number == 2  # первая пара в Пн пустая


def test_week_and_nearest_day():
    s = load("cg198.htm")
    today = date(2026, 12, 8)  # вторник
    week = sch.week_days(s, today)
    assert [d.date.day for d in week] == [7, 8, 9, 10, 11, 12]
    nxt = sch.week_days(s, today, offset_weeks=1)
    assert [d.date.day for d in nxt] == [14, 15, 16, 17, 18, 19]
    # понедельник уже прошёл — берём следующий
    assert sch.nearest_weekday(s, 0, today).date == date(2026, 12, 14)
    assert sch.nearest_weekday(s, 1, today).date == date(2026, 12, 8)


def test_diff_detects_changed_future_day():
    old = load("cg198.htm")
    new = load("cg198.htm")
    day = sch.find_day(new, date(2026, 12, 10))
    day.pairs[0] = dataclasses.replace(
        day.pairs[0], lessons=(sch.Lesson("Замена", "101", "Иванов И.И."),)
    )
    past = sch.find_day(new, date(2026, 12, 7))
    past.pairs.clear()
    changed = sch.diff_days(old, new, date(2026, 12, 8))
    assert [d.date for d in changed] == [date(2026, 12, 10)]
    assert sch.diff_days(old, load("cg198.htm"), date(2026, 12, 8)) == []


def test_subgroups_and_escaping():
    page = """<h1>Группа: 1</h1><table class="inf">
    <tr><td class="hd" rowspan="1">01.09.2026<br>Вт-1</td><td class="hd">2</td>
    <td class="ur" colspan="1"><a class="z1">A &lt;b&gt;</a> <a class="z2">1</a><br><a class="z3">T1</a></td>
    <td class="ur" colspan="1"><a class="z1">B</a> <a class="z2">2</a><br><a class="z3">T2</a></td></tr>
    </table>"""
    s = sch.parse_schedule(page)
    les = s.days[0].pairs[0].lessons
    assert [(l.subject, l.subgroup) for l in les] == [("A <b>", 1), ("B", 2)]
    text = sch.format_day(s.days[0], date(2026, 9, 1))
    assert "A &lt;b&gt;" in text and "подгр. 2" in text and "сегодня" in text


def test_decode_cp1251():
    raw = '<meta charset="windows-1251"><h1>Группа</h1>'.encode("cp1251")
    assert "Группа" in sch.decode_html(raw)
