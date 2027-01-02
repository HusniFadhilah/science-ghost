import { load, save } from "./store";
export interface Watched { doi: string; title: string; status: string; events: number; citers: string[]; checked: string; log?: { at: string; newlyIndexed: number; newlyPublished: number; status: string; statusChanged: boolean; source: string }[]; }
export const watchlist = () => load<Watched[]>("watch", []);
export const setWatchlist = (w: Watched[]) => save("watch", w);
export const addToWatchlist = (item: Watched) => setWatchlist([item, ...watchlist().filter((w) => w.doi !== item.doi)]);

/** Newly indexed = not seen at the last check. Newly published = publication date after the last check. */
export function diffCiters(previous: Watched, current: { id: string; date: string | null }[]) {
  const seen = new Set(previous.citers);
  const fresh = current.filter((c) => !seen.has(c.id));
  return { newlyIndexed: fresh.length, newlyPublished: fresh.filter((c) => c.date && c.date > previous.checked).length };
}
