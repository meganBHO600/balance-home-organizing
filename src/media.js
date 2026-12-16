/**
 * Photos uploaded from /admin.
 *
 * Stored in D1 alongside the posts rather than in R2: the editor shrinks every
 * photo to a web-sized JPEG before sending it (well under D1's 2 MB value
 * limit), and it means no extra Cloudflare product, bucket or binding to set up
 * or keep paid. If the blog ever carries hundreds of photos, move this to R2 —
 * only this file changes, the /media/<key> addresses stay the same.
 */

const MAX_BYTES = 1_500_000;

const EXT = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif' };

/** Work out the real type from the file's first bytes; never trust the header. */
export function sniffImage(bytes) {
  const b = bytes;
  if (b.length > 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return 'image/jpeg';
  if (b.length > 8 && b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) return 'image/png';
  if (b.length > 6 && b[0] === 0x47 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x38) return 'image/gif';
  if (b.length > 12 && b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46 &&
      b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50) return 'image/webp';
  return null;
}

export async function ensureMedia(env) {
  await env.DB.prepare(
    `CREATE TABLE IF NOT EXISTS media (
       key        TEXT PRIMARY KEY,
       mime       TEXT NOT NULL,
       data       BLOB NOT NULL,
       created_at INTEGER NOT NULL
     )`
  ).run();
}

/** Save an uploaded photo. Returns { path } or { error, status }. */
export async function saveMedia(env, request) {
  const buf = await request.arrayBuffer();
  if (!buf.byteLength) return { error: 'No photo was received.', status: 400 };
  if (buf.byteLength > MAX_BYTES) return { error: 'That photo is too large.', status: 413 };

  const mime = sniffImage(new Uint8Array(buf));
  if (!mime) return { error: 'That file is not a photo. Use a JPG or PNG.', status: 415 };

  await ensureMedia(env);
  const key = crypto.randomUUID().replace(/-/g, '').slice(0, 16);
  await env.DB.prepare('INSERT INTO media (key, mime, data, created_at) VALUES (?, ?, ?, ?)')
    .bind(key, mime, buf, Date.now()).run();
  return { path: `/media/${key}.${EXT[mime]}` };
}

export async function serveMedia(env, key) {
  const missing = () => new Response('Not found', { status: 404 });
  try {
    const row = await env.DB.prepare('SELECT mime, data FROM media WHERE key = ?').bind(key).first();
    if (!row || !row.data) return missing();
    // D1 hands a BLOB back as an ArrayBuffer or a plain array of numbers.
    return new Response(new Uint8Array(row.data), {
      headers: {
        'content-type': row.mime,
        // the key is random and never reused, so this can be cached for good
        'cache-control': 'public, max-age=31536000, immutable',
        'x-content-type-options': 'nosniff',
      },
    });
  } catch (err) {
    console.error('media lookup failed:', key, err && err.message);
    return missing();
  }
}
