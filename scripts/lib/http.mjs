// Generic bounded GET utility for preparation probes. Not a scientific API adapter.
import { setTimeout as delay } from 'node:timers/promises';

export async function getJson(url, {
  fetchImpl = globalThis.fetch, attempts = 3, timeoutMs = 10000,
  maxBytes = 2_000_000, wait = delay, userAgent = 'FoliaTrace/0.9 (small public API exploration)'
} = {}) {
  const parsed = new URL(url);
  if (parsed.protocol !== 'https:') throw new Error('HTTPS required');
  if (!Number.isInteger(attempts) || attempts < 1 || attempts > 5) throw new Error('Invalid attempt bound');
  if (timeoutMs < 1 || maxBytes < 1) throw new Error('Invalid request bound');
  for (let attempt = 1; attempt <= attempts; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(new Error('Request timeout')), timeoutMs);
    let retryMs = Math.min(1000 * 2 ** (attempt - 1), 10000);
    try {
      const response = await fetchImpl(parsed, {
        method: 'GET', redirect: 'error', signal: controller.signal,
        headers: { 'Accept': 'application/json', 'User-Agent': userAgent }
      });
      if (!response.ok) {
        await response.body?.cancel();
        const retryable = response.status === 429 || response.status >= 500;
        if (!retryable || attempt === attempts) throw Object.assign(new Error(`HTTP ${response.status}`), { terminal: true });
        const header = response.headers.get('retry-after');
        if (header) {
          const value = /^\d+(\.\d+)?$/.test(header) ? Number(header) * 1000 : Date.parse(header) - Date.now();
          if (Number.isFinite(value) && value >= 0) {
            if (value > 30000) throw Object.assign(new Error('Retry-After exceeds probe wait bound; stop'), { terminal: true });
            retryMs = value;
          }
        }
      } else {
        const declared = Number(response.headers.get('content-length'));
        if (declared > maxBytes) {
          await response.body?.cancel();
          throw Object.assign(new Error('Response too large'), { terminal: true });
        }
        const type = response.headers.get('content-type') ?? '';
        if (!type.includes('json')) {
          await response.body?.cancel();
          throw Object.assign(new Error('Expected JSON response'), { terminal: true });
        }
        const reader = response.body.getReader();
        const chunks = [];
        let length = 0;
        try {
          for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            length += value.byteLength;
            if (length > maxBytes) {
              await reader.cancel();
              throw Object.assign(new Error('Response too large'), { terminal: true });
            }
            chunks.push(Buffer.from(value));
          }
        } finally { reader.releaseLock(); }
        const body = Buffer.concat(chunks).toString('utf8');
        let data;
        try { data = JSON.parse(body); }
        catch { throw Object.assign(new Error('Invalid JSON response'), { terminal: true }); }
        return { data, body, status: response.status, attempts: attempt, bytes: length };
      }
    } catch (error) {
      if (error.terminal || attempt === attempts) throw error;
    } finally { clearTimeout(timer); }
    await wait(retryMs);
  }
  throw new Error('Request failed');
}
