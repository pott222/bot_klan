// Оформление расписания в сообщения Telegram (parse_mode: HTML).

const WEEKDAYS_FULL = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'];
const PAIR_EMOJI = ['0️⃣', '1️⃣', '2️⃣', '3️⃣', '4️⃣', '5️⃣', '6️⃣', '7️⃣', '8️⃣', '9️⃣'];

export function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export function formatDay(day, today = null) {
  let title = WEEKDAYS_FULL[day.weekday];
  if (day.date) title += `, ${day.date.slice(8, 10)}.${day.date.slice(5, 7)}`;

  const tags = [];
  if (day.week) tags.push(`неделя ${day.week}`);
  if (today && day.date) {
    const delta = Math.round((Date.parse(day.date) - Date.parse(today)) / 86_400_000);
    if (delta === 0) tags.push('сегодня');
    else if (delta === 1) tags.push('завтра');
  }
  let head = `📅 <b>${esc(title)}</b>`;
  if (tags.length) head += `  <i>· ${tags.join(' · ')}</i>`;

  if (!day.pairs.length) return `${head}\n\n🎉 Пар нет — отдыхаем`;

  const lines = [head, ''];
  for (const pair of day.pairs) {
    const emoji = PAIR_EMOJI[pair.n] ?? `${pair.n}.`;
    pair.lessons.forEach((les, i) => {
      const sub = les.subgroup ? ` <i>(подгр. ${les.subgroup})</i>` : '';
      lines.push(`${i === 0 ? emoji : '   '} <b>${esc(les.subject)}</b>${sub}`);
      const details = [];
      if (les.room) details.push(`🚪 ${esc(les.room)}`);
      if (les.teacher) details.push(`👤 ${esc(les.teacher)}`);
      if (details.length) lines.push(`      ${details.join('  ·  ')}`);
    });
  }
  return lines.join('\n');
}

export function formatDays(days, today = null) {
  return days.map((d) => formatDay(d, today)).join('\n\n━━━━━━━━━━━━━━\n\n');
}

export function formatFooter(schedule) {
  const parts = [];
  if (schedule.updated) parts.push(schedule.updated);
  if (schedule.fetchedAt) {
    const t = new Date(schedule.fetchedAt * 1000 + 3 * 3600_000).toISOString().slice(11, 16);
    parts.push(`проверено ботом в ${t}`);
  }
  return parts.length ? `\n\n<i>🔄 ${esc(parts.join(' · '))}</i>` : '';
}
