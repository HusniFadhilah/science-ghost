"use client";
import { useEffect, useState } from "react";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const cache = new Map<string, Promise<unknown>>();

export function fetchData<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    const p = fetch(`${BASE}/data/${path}`).then((r) => { if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`); return r.json(); });
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return cache.get(path) as Promise<T>;
}

export function useData<T>(path: string | null) {
  const [state, set] = useState<{ data?: T; error?: string; path?: string | null }>({});
  useEffect(() => {
    let live = true;
    if (!path) return;
    fetchData<T>(path).then((data) => live && set({ data, path }), (e) => live && set({ error: String(e.message ?? e), path }));
    return () => { live = false; };
  }, [path]);
  return state.path === path ? state : {};
}
