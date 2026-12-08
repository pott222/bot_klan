// Загрузка расписания с сайта и хранение в kv: снимок расписания и подписчики.

import { fetch, kv } from 'sdk';
import { SCHEDULE_URL } from './config.js';
import { decodeBody } from './cp1251.js';
import { parseSchedule } from './parse.js';
import { diffDays, localDate } from './days.js';

const SCHEDULE_KEY = 'schedule';
const SUB_PREFIX = 'sub:';

export async function loadSchedule() {
  return kv.get(SCHEDULE_KEY);
}

export async function downloadSchedule() {
  const res = await fetch(SCHEDULE_URL, { headers: { 'User-Agent': 'Mozilla/5.0 (schedule-bot)' } });
  if (!res.ok) throw new Error(`Сайт расписания ответил ${res.status} ${res.statusText}`);
  const chunks = [];
  for await (const chunk of res.body) chunks.push(chunk);
  const page = decodeBody(chunks, res.headers.get('content-type') ?? '');
  if (!page.includes('Группа')) {
    throw new Error('Страница скачалась, но не похожа на расписание (сменилась разметка или кодировка?)');
  }
  return parseSchedule(page);
}

/** Скачивает расписание, сохраняет и возвращает { schedule, changed }. */
export async function refreshSchedule() {
  const fresh = await downloadSchedule();
  fresh.fetchedAt = Math.floor(Date.now() / 1000);
  const old = await kv.get(SCHEDULE_KEY);
  await kv.set(SCHEDULE_KEY, fresh);
  return { schedule: fresh, changed: diffDays(old, fresh, localDate(Date.now())) };
}

export async function subscribe(chatId) {
  await kv.set(`${SUB_PREFIX}${chatId}`, 1);
}

export async function unsubscribe(chatId) {
  return kv.delete(`${SUB_PREFIX}${chatId}`);
}

export async function isSubscribed(chatId) {
  return (await kv.get(`${SUB_PREFIX}${chatId}`)) !== null;
}

export async function allSubscribers() {
  const ids = [];
  let cursor = null;
  do {
    const page = await kv.list({ prefix: SUB_PREFIX, limit: 1000, cursor });
    for (const key of page.keys) ids.push(Number(key.slice(SUB_PREFIX.length)));
    cursor = page.cursor;
  } while (cursor !== null);
  return ids;
}
