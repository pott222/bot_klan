// Отвечает на сообщения: кнопки и команды с расписанием.

import { api } from 'sdk';
import { STALE_AFTER_SEC } from '../lib/config.js';
import { addDays, findDay, localDate, nearestWeekday, weekDays, weekdayOf } from '../lib/days.js';
import { esc, formatDays, formatFooter } from '../lib/format.js';
import { WEEKDAYS_SHORT } from '../lib/parse.js';
import { isSubscribed, loadSchedule, refreshSchedule, subscribe, unsubscribe } from '../lib/store.js';

const BTN = {
  today: '📍 Сегодня',
  tomorrow: '⏭ Завтра',
  week: '🗓 Эта неделя',
  next: '➡️ След. неделя',
  notify: '🔔 Уведомления',
};
const DAY_BUTTONS = WEEKDAYS_SHORT.slice(0, 6);

const KEYBOARD = {
  keyboard: [
    [{ text: BTN.today }, { text: BTN.tomorrow }],
    DAY_BUTTONS.map((text) => ({ text })),
    [{ text: BTN.week }, { text: BTN.next }],
    [{ text: BTN.notify }],
  ],
  resize_keyboard: true,
  is_persistent: true,
  input_field_placeholder: 'Выбери день',
};

function reply(chatId, text) {
  return api.sendMessage({
    chat_id: chatId,
    text,
    parse_mode: 'HTML',
    reply_markup: KEYBOARD,
    link_preview_options: { is_disabled: true },
  });
}

async function getSchedule() {
  let schedule = await loadSchedule();
  const now = Math.floor(Date.now() / 1000);
  if (!schedule || now - (schedule.fetchedAt ?? 0) > STALE_AFTER_SEC) {
    try {
      ({ schedule } = await refreshSchedule());
    } catch (e) {
      console.warn('refresh on demand failed', String(e));
      if (!schedule) throw e;
    }
  }
  return schedule;
}

// "/today@MyBot arg" → "/today"
function command(text) {
  const m = /^\/(\w+)(@\w+)?/.exec(text);
  return m ? m[1].toLowerCase() : null;
}

export default async function (message) {
  const chatId = message.chat.id;
  const text = (message.text ?? '').trim();
  const cmd = command(text);

  if (cmd === 'start') {
    await subscribe(chatId);
    let group = '…';
    try {
      group = esc((await getSchedule()).group);
    } catch {}
    return reply(
      chatId,
      `👋 Привет! Я слежу за расписанием группы <b>${group}</b>.\n\n` +
        'Жми кнопки снизу, чтобы посмотреть пары на нужный день.\n' +
        'Сайт я проверяю каждые 10 минут и сам напишу, если расписание поменяется 🔔\n\n' +
        'Команды: /today /tomorrow /week /next /notify',
    );
  }

  if (cmd === 'notify' || text === BTN.notify) {
    if (await isSubscribed(chatId)) {
      await unsubscribe(chatId);
      return reply(chatId, '🔕 Уведомления об изменениях выключены.');
    }
    await subscribe(chatId);
    return reply(chatId, '🔔 Уведомления включены — напишу, как только расписание поменяется.');
  }

  const today = localDate(Date.now());
  let pick; // (schedule) => { days, empty }
  if (cmd === 'today' || text === BTN.today) {
    pick = (s) => ({ days: [findDay(s, today)], empty: '🤷 На сегодня в расписании ничего нет.' });
  } else if (cmd === 'tomorrow' || text === BTN.tomorrow) {
    pick = (s) => ({ days: [findDay(s, addDays(today, 1))], empty: '🤷 На завтра в расписании ничего нет.' });
  } else if (cmd === 'week' || text === BTN.week) {
    pick = (s) => ({ days: weekDays(s, today), empty: '🤷 На эту неделю расписания на сайте нет.' });
  } else if (cmd === 'next' || text === BTN.next) {
    pick = (s) => ({ days: weekDays(s, today, 1), empty: '🤷 Расписание на следующую неделю ещё не выложили.' });
  } else if (DAY_BUTTONS.includes(text)) {
    const wd = DAY_BUTTONS.indexOf(text);
    pick = (s) => ({ days: [nearestWeekday(s, wd, today)], empty: '🤷 На этот день расписания нет.' });
  } else {
    return reply(chatId, `Выбери день кнопкой снизу 👇\nСегодня ${WEEKDAYS_SHORT[weekdayOf(today)]}.`);
  }

  let schedule;
  try {
    schedule = await getSchedule();
  } catch (e) {
    console.error(e);
    return reply(chatId, `😵 Не получилось загрузить расписание с сайта.\n<i>${esc(String(e.message ?? e))}</i>`);
  }
  const { days, empty } = pick(schedule);
  const found = days.filter(Boolean);
  await reply(chatId, (found.length ? formatDays(found, today) : empty) + formatFooter(schedule));
}
