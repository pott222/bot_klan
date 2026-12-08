// Декодер windows-1251 → строка. На сайте колледжа страницы в этой кодировке,
// а в рантайме Telegram Serverless нет TextDecoder для неё (и npm-пакетов тоже).

// Символы для байтов 0x80–0xBF; 0xC0–0xFF — это подряд А–я (U+0410–U+044F).
const HIGH =
  'ЂЃ‚ѓ„…†‡€‰Љ‹ЊЌЋЏ' +
  'ђ‘’“”•–—\u0098™љ›њќћџ' +
  '\u00A0ЎўЈ¤Ґ¦§Ё©Є«¬\u00AD®Ї' +
  '°±Ііґµ¶·ё№є»јЅѕї';

export function decodeCp1251(bytes) {
  let out = '';
  for (let i = 0; i < bytes.length; i++) {
    const b = bytes[i];
    if (b < 0x80) out += String.fromCharCode(b);
    else if (b >= 0xc0) out += String.fromCharCode(0x0410 + b - 0xc0);
    else out += HIGH[b - 0x80];
  }
  return out;
}

export function decodeUtf8(bytes) {
  return new TextDecoder('utf-8').decode(bytes);
}

// Склеивает куски ответа (Uint8Array или строки) и выбирает кодировку.
export function decodeBody(chunks, contentType = '') {
  if (chunks.every((c) => typeof c === 'string')) return chunks.join('');

  const parts = chunks.map((c) =>
    typeof c === 'string' ? new TextEncoder().encode(c) : c instanceof Uint8Array ? c : new Uint8Array(c),
  );
  const total = parts.reduce((n, p) => n + p.length, 0);
  const bytes = new Uint8Array(total);
  let off = 0;
  for (const p of parts) {
    bytes.set(p, off);
    off += p.length;
  }

  let charset = /charset=([\w-]+)/i.exec(contentType)?.[1];
  if (!charset) {
    const head = decodeCp1251(bytes.subarray(0, 2048));
    charset = /charset=["']?([\w-]+)/i.exec(head)?.[1] ?? 'windows-1251';
  }
  charset = charset.toLowerCase();
  if (charset === 'utf-8' || charset === 'utf8') return decodeUtf8(bytes);
  return decodeCp1251(bytes);
}
