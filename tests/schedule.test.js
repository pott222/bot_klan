import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseSchedule } from '../tgcloud/lib/parse.js';
import { decodeBody, decodeCp1251 } from '../tgcloud/lib/cp1251.js';
import { diffDays, findDay, localDate, nearestWeekday, weekDays } from '../tgcloud/lib/days.js';
import { formatDay, formatFooter } from '../tgcloud/lib/format.js';

const page = readFileSync(new URL('./fixtures/cg198.htm', import.meta.url), 'utf8');
const load = () => parseSchedule(page);

test('разбирает две недели фактического расписания', () => {
  const s = load();
  assert.equal(s.group, '832');
  assert.equal(s.days.length, 14);
  assert.deepEqual([s.days[0].date, s.days[0].weekday, s.days[0].week], ['2026-12-07', 0, 1]);
  assert.deepEqual([s.days[13].date, s.days[13].week], ['2026-12-20', 2]);
  assert.match(s.updated, /Обновлено/);
});

test('пары понедельника', () => {
  const mon = load().days[0];
  assert.deepEqual(mon.pairs.map((p) => p.n), [1, 2, 3, 4, 5]);
  assert.deepEqual(mon.pairs[0].lessons[0], { subject: 'ТОСВТ', room: '132', teacher: 'Чирков А.А.', subgroup: null });
});

test('выходной без пар', () => {
  const sun = findDay(load(), '2026-12-13');
  assert.equal(sun.weekday, 6);
  assert.equal(sun.pairs.length, 0);
  assert.match(formatDay(sun), /Пар нет/);
});

test('неделя, следующая неделя и ближайший день', () => {
  const s = load();
  const today = '2026-12-08';
  assert.deepEqual(weekDays(s, today).map((d) => d.date.slice(8)), ['07', '08', '09', '10', '11', '12']);
  assert.deepEqual(weekDays(s, today, 1).map((d) => d.date.slice(8)), ['14', '15', '16', '17', '18', '19']);
  assert.equal(nearestWeekday(s, 0, today).date, '2026-12-14');
  assert.equal(nearestWeekday(s, 1, today).date, '2026-12-08');
});

test('находит изменения только в будущих днях', () => {
  const old = load();
  const fresh = load();
  findDay(fresh, '2026-12-10').pairs[0].lessons = [{ subject: 'Замена', room: '101', teacher: 'Иванов И.И.', subgroup: null }];
  findDay(fresh, '2026-12-07').pairs = [];
  assert.deepEqual(diffDays(old, fresh, '2026-12-08').map((d) => d.date), ['2026-12-10']);
  assert.deepEqual(diffDays(old, load(), '2026-12-08'), []);
  assert.deepEqual(diffDays(null, fresh, '2026-12-08'), []);
});

test('подгруппы и экранирование', () => {
  const html = `<h1>Группа: 1</h1><table class="inf">
    <tr><td class="hd" rowspan="1">01.09.2026<br>Вт-1</td><td class="hd">2</td>
    <td class="ur" colspan="1"><a class="z1">A &lt;b&gt;</a> <a class="z2">1</a><br><a class="z3">T1</a></td>
    <td class="ur" colspan="1"><a class="z1">B</a> <a class="z2">2</a><br><a class="z3">T2</a></td></tr></table>`;
  const s = parseSchedule(html);
  assert.deepEqual(s.days[0].pairs[0].lessons.map((l) => [l.subject, l.subgroup]), [['A <b>', 1], ['B', 2]]);
  const text = formatDay(s.days[0], '2026-09-01');
  assert.match(text, /A &lt;b&gt;/);
  assert.match(text, /подгр\. 2/);
  assert.match(text, /сегодня/);
});

test('windows-1251: всю кириллицу и типографику', () => {
  const bytes = new Uint8Array(256 - 0x80).map((_, i) => 0x80 + i);
  const ref = new TextDecoder('windows-1251').decode(bytes);
  assert.equal(decodeCp1251(bytes), ref);
});

test('decodeBody: байты в cp1251, строки как есть', () => {
  const html = '<meta charset="windows-1251"><h1>Группа: 832</h1>';
  const bytes = Uint8Array.from(html, (ch) => {
    const c = ch.charCodeAt(0);
    return c >= 0x410 && c <= 0x44f ? c - 0x410 + 0xc0 : c;
  });
  assert.equal(decodeBody([bytes.slice(0, 10), bytes.slice(10)]), html);
  assert.equal(decodeBody([html]), html);
  assert.equal(decodeBody([new TextEncoder().encode(html)], 'text/html; charset=utf-8'), html);
});

test('московская дата и подвал', () => {
  assert.equal(localDate(Date.parse('2026-12-08T22:30:00Z')), '2026-12-09');
  assert.match(formatFooter({ updated: 'Обновлено: x', fetchedAt: Date.parse('2026-12-08T09:05:00Z') / 1000 }), /12:05/);
});
