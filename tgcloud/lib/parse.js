// Разбор страницы расписания rasp.vgppk.ru (страница «Неделя», cg<id>.htm).
// Без npm-пакетов: только регулярки, страница генерируется программой и
// у неё стабильная разметка.

export const WEEKDAYS_SHORT = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

const ENTITIES = { nbsp: ' ', amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", laquo: '«', raquo: '»', ndash: '–', mdash: '—' };

export function decodeEntities(s) {
  return s.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (m, e) => {
    if (e[0] === '#') {
      const code = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
      return Number.isFinite(code) ? String.fromCodePoint(code) : m;
    }
    return ENTITIES[e.toLowerCase()] ?? m;
  });
}

function text(htmlPart) {
  return decodeEntities(htmlPart.replace(/<br\s*\/?>/gi, ' ').replace(/<[^>]*>/g, ''))
    .replace(/ /g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function hasClass(attrs, cls) {
  const m = /class\s*=\s*["']?([^"'>]*)/i.exec(attrs);
  return !!m && m[1].split(/\s+/).includes(cls);
}

function cellsOf(rowHtml) {
  const cells = [];
  const re = /<td\b([^>]*)>([\s\S]*?)<\/td>/gi;
  let m;
  while ((m = re.exec(rowHtml))) cells.push({ attrs: m[1], html: m[2] });
  return cells;
}

function parseLessons(cell, subgroup) {
  const byClass = { z1: [], z2: [], z3: [] };
  const re = /<a\b([^>]*)>([\s\S]*?)<\/a>/gi;
  let m;
  while ((m = re.exec(cell.html))) {
    for (const cls of ['z1', 'z2', 'z3']) if (hasClass(m[1], cls)) byClass[cls].push(text(m[2]));
  }
  if (!byClass.z1.length) {
    const t = text(cell.html);
    return t ? [{ subject: t, room: '', teacher: '', subgroup }] : [];
  }
  return byClass.z1.map((subject, i) => ({
    subject,
    room: byClass.z2[i] ?? '',
    teacher: byClass.z3[i] ?? '',
    subgroup,
  }));
}

/**
 * @returns {{ group: string, updated: string, days: Array<{
 *   date: string|null, weekday: number, week: number|null,
 *   pairs: Array<{ n: number, lessons: Array<{subject, room, teacher, subgroup}> }> }> }}
 */
export function parseSchedule(page) {
  const group = text(/<h1[^>]*>\s*Группа:([\s\S]*?)<\/h1>/i.exec(page)?.[1] ?? '');
  const tableHtml = /<table\b[^>]*class\s*=\s*["']?inf\b[\s\S]*?<\/table>/i.exec(page)?.[0];
  if (!tableHtml) throw new Error('На странице не найдена таблица расписания');

  const days = [];
  let current = null;
  const rowRe = /<tr\b[^>]*>([\s\S]*?)<\/tr>/gi;
  let row;
  while ((row = rowRe.exec(tableHtml))) {
    let cells = cellsOf(row[1]);
    if (!cells.length) continue;

    if (/rowspan/i.test(cells[0].attrs) && hasClass(cells[0].attrs, 'hd')) {
      const label = text(cells[0].html);
      const wd = /(Пн|Вт|Ср|Чт|Пт|Сб|Вс)(?:-(\d))?/.exec(label);
      if (!wd) continue;
      const dm = /(\d{2})\.(\d{2})\.(\d{4})/.exec(label);
      current = {
        date: dm ? `${dm[3]}-${dm[2]}-${dm[1]}` : null,
        weekday: WEEKDAYS_SHORT.indexOf(wd[1]),
        week: wd[2] ? Number(wd[2]) : null,
        pairs: [],
      };
      days.push(current);
      cells = cells.slice(1);
    }

    if (!current || !cells.length || !hasClass(cells[0].attrs, 'hd')) continue;
    const num = text(cells[0].html);
    if (!/^\d+$/.test(num)) continue;

    const lessonCells = cells.slice(1);
    const split = lessonCells.length > 1; // две ячейки — занятие по подгруппам
    const lessons = lessonCells.flatMap((c, i) => parseLessons(c, split ? i + 1 : null));
    if (lessons.length) current.pairs.push({ n: Number(num), lessons });
  }

  if (!days.length) throw new Error('Не удалось найти ни одного дня в расписании');
  const updated = text(/<div[^>]*class\s*=\s*["']?ref[^>]*>([\s\S]*?)<\/div>/i.exec(page)?.[1] ?? '');
  return { group, updated, days };
}
