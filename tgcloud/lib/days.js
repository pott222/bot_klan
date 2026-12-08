// Работа с датами и поиск дней в расписании. Даты — строки 'YYYY-MM-DD'.

// Воронеж живёт по Москве (UTC+3, без перехода на летнее время).
export const TZ_OFFSET_HOURS = 3;

export function localDate(unixMs, offsetHours = TZ_OFFSET_HOURS) {
  return new Date(unixMs + offsetHours * 3600_000).toISOString().slice(0, 10);
}

export function addDays(iso, n) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export function weekdayOf(iso) {
  return (new Date(`${iso}T00:00:00Z`).getUTCDay() + 6) % 7; // 0 = понедельник
}

export function findDay(schedule, iso) {
  return schedule.days.find((d) => d.date === iso) ?? null;
}

/** Ближайший (сегодня или позже) день с нужным днём недели. */
export function nearestWeekday(schedule, weekday, today) {
  const dated = schedule.days.filter((d) => d.date).sort((a, b) => a.date.localeCompare(b.date));
  return (
    dated.find((d) => d.weekday === weekday && d.date >= today) ??
    [...dated].reverse().find((d) => d.weekday === weekday) ??
    schedule.days.find((d) => d.weekday === weekday) ??
    null
  );
}

/** Пн–Сб календарной недели, куда входит today (+ смещение в неделях). */
export function weekDays(schedule, today, offsetWeeks = 0) {
  const monday = addDays(today, -weekdayOf(today) + 7 * offsetWeeks);
  const result = [];
  for (let i = 0; i < 6; i++) {
    const d = findDay(schedule, addDays(monday, i));
    if (d) result.push(d);
  }
  return result;
}

const dayKey = (d) => JSON.stringify(d.pairs);

/** Дни (сегодня и позже), у которых поменялись пары. */
export function diffDays(oldSch, newSch, today) {
  if (!oldSch) return [];
  const prev = new Map(oldSch.days.filter((d) => d.date).map((d) => [d.date, d]));
  return newSch.days.filter((d) => {
    if (!d.date || d.date < today) return false;
    const p = prev.get(d.date);
    return p !== undefined && dayKey(p) !== dayKey(d);
  });
}
