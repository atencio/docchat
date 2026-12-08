const KEY = "docchat.session-id";

/** Anonymous per-browser session id, sent as `X-Session-Id` (no login required). */
export function getSessionId(): string {
  try {
    let id = localStorage.getItem(KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    return "guest";
  }
}
