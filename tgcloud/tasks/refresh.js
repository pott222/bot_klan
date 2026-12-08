// Запускается по расписанию (см. tgcloud.jsonc): скачивает расписание с сайта,
// сохраняет его и рассылает подписчикам изменившиеся дни.

import { tasks } from 'sdk';
import { localDate } from '../lib/days.js';
import { formatDays } from '../lib/format.js';
import { allSubscribers, refreshSchedule } from '../lib/store.js';

export default async function (input, ctx) {
  const { schedule, changed } = await refreshSchedule();
  console.info('schedule refreshed', { days: schedule.days.length, changed: changed.length });
  if (!changed.length) return;

  const text = '⚠️ <b>Расписание изменилось!</b>\n\n' + formatDays(changed, localDate(Date.now()));
  const chatIds = await allSubscribers();
  // Рассылку делает отдельная задача, чтобы не задерживать следующие проверки.
  await tasks.enqueue('notify', { text, chatIds });
}
