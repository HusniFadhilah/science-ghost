/** Per-browser storage. Failures (private mode, quota) are tolerated. */
export function load<T>(key: string, fallback: T): T {
  try { const v = localStorage.getItem("sg:" + key); return v ? (JSON.parse(v) as T) : fallback; } catch { return fallback; }
}
export function save(key: string, value: unknown): boolean {
  try { localStorage.setItem("sg:" + key, JSON.stringify(value)); return true; } catch { return false; }
}
export function remove(key: string) { try { localStorage.removeItem("sg:" + key); } catch { /* ignore */ } }
