export class ApiError extends Error { constructor(message, status) { super(message); this.status = status; } }

/** POST JSON to the Designer server. The custom header is what the server requires (other pages cannot send it). */
export async function post(path, args = {}) {
  let res;
  try {
    res = await fetch(path, { method: "POST", headers: { "X-Designer": "1", "Content-Type": "application/json" }, body: JSON.stringify(args) });
  } catch (e) { throw new ApiError("The Designer server is not reachable. Is `pdfreport designer` still running?", 0); }
  let data = {};
  try { data = await res.json(); } catch (e) { /* non-JSON error page */ }
  if (!res.ok) throw new ApiError(data.error || `Request failed (${res.status})`, res.status);
  return data;
}
export const pageUrl = (file, stamp) => `/preview/${encodeURIComponent(file)}?t=${stamp}`;
