// Рассылает текст подписчикам пачками; при flood control продолжает позже.

import { api, tasks } from 'sdk';

const BATCH = 25;

export default async function ({ text, chatIds = [], offset = 0 }, ctx) {
  const end = Math.min(offset + BATCH, chatIds.length);
  for (let i = offset; i < end; i++) {
    try {
      await api.sendMessage({ chat_id: chatIds[i], text, parse_mode: 'HTML' });
    } catch (e) {
      const retry = e.parameters?.retry_after;
      if (retry) {
        return tasks.enqueue(ctx.task.name, { text, chatIds, offset: i }, { delay: retry });
      }
      console.warn('send failed', chatIds[i], e.description ?? String(e)); // заблокировал бота и т.п.
    }
  }
  if (end < chatIds.length) {
    await tasks.enqueue(ctx.task.name, { text, chatIds, offset: end });
  }
}
