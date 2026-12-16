// App-wide data: one cached copy of /api/home that every view reads (stale-while-revalidate), plus helpers over it.
import { post } from "./api.js";

const state = { status: "idle", data: null, error: null, at: 0 };
const subs = new Set();
let inflight = null;
const emit = () => subs.forEach((fn) => fn(state));

export const app = {
  get: () => state,
  get data() { return state.data; },
  subscribe(fn) { subs.add(fn); return () => subs.delete(fn); },
  /** Load /api/home. Concurrent callers share one request; `force` refetches even when data is cached. */
  load(force = false) {
    if (inflight) return inflight;
    if (!force && state.data && Date.now() - state.at < 20_000) return Promise.resolve(state.data);
    state.status = state.data ? "refreshing" : "loading"; state.error = null; emit();
    inflight = post("/api/home").then((d) => { state.data = d; state.status = "ready"; state.at = Date.now(); return d; })
      .catch((e) => { state.error = e; state.status = state.data ? "stale" : "error"; throw e; })
      .finally(() => { inflight = null; emit(); });
    return inflight;
  },
  template: (name) => (state.data ? state.data.templates.find((t) => t.name === name) : null) || null,
  section: (name) => (state.data ? state.data.sections.find((s) => s.name === name) : null) || null,
};

/** Templates that are live in the library (everything except archived). */
export const liveTemplates = (data) => (data ? data.templates.filter((t) => t.status !== "archived") : []);
export const reportsUsing = (data, sub) => (data ? data.templates.filter((t) => t.status !== "archived" && t.parts.some((p) => p.sub_area === sub)) : []);
/** Does a provider have data of the kind a template needs? */
export const fits = (provider, template) => !!(template && provider && (template.informational ? provider.informational : provider.interim));
export const kindOf = (t) => (t && t.informational ? "informational" : "interim");
