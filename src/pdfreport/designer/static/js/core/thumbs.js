// First-page thumbnails: GET /thumb/<name>?etag=. 200 = PNG, 202 = still being made (poll with backoff), 404 = none.
const cache = new Map();            // key -> {state: "ready", url} | {state: "none"}
const waiting = new Map();          // key -> Set of listeners while a poll is running
const DELAYS = [1200, 2000, 3000, 4500, 6000, 8000];
const GIVE_UP_MS = 4 * 60_000;

export const thumbKey = (name, etag) => `${name}@${etag}`;
export const nextDelay = (attempt) => DELAYS[Math.min(attempt, DELAYS.length - 1)];

async function poll(key, name, etag, started, attempt) {
  const listeners = waiting.get(key);
  if (!listeners || !listeners.size) { waiting.delete(key); return; }          // everyone left: stop asking
  let result;
  try {
    const res = await fetch(`/thumb/${encodeURIComponent(name)}?etag=${encodeURIComponent(etag)}`, { cache: "no-store" });
    if (res.status === 200) result = { state: "ready", url: URL.createObjectURL(await res.blob()) };
    else if (res.status === 202) result = null;
    else result = { state: "none" };
  } catch { result = Date.now() - started > 15_000 ? { state: "none" } : null; }
  if (!result && Date.now() - started > GIVE_UP_MS) result = { state: "none", timedOut: true };
  if (result) { cache.set(key, result); const ls = waiting.get(key); waiting.delete(key); ls && ls.forEach((fn) => fn(result)); return; }
  waiting.get(key)?.forEach((fn) => fn({ state: "pending", attempt }));
  setTimeout(() => poll(key, name, etag, started, attempt + 1), nextDelay(attempt));
}

/** Ask for a thumbnail. `onState` is called with {state: pending|ready|none}. Returns a function that stops listening. */
export function loadThumb(name, etag, onState) {
  const key = thumbKey(name, etag);
  if (cache.has(key)) { onState(cache.get(key)); return () => {}; }
  onState({ state: "pending", attempt: 0 });
  if (!waiting.has(key)) { waiting.set(key, new Set()); waiting.get(key).add(onState); poll(key, name, etag, Date.now(), 0); }
  else waiting.get(key).add(onState);
  return () => { const s = waiting.get(key); s && s.delete(onState); };
}
export const forgetThumb = (name, etag) => { const k = thumbKey(name, etag); const c = cache.get(k); if (c && c.url) URL.revokeObjectURL(c.url); cache.delete(k); };
