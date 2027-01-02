"use client";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { ID } from "./dict.id";
import { load, save } from "./store";

export type Lang = "en" | "id";
/** Marks a string for translation where it is defined away from its t() call. */
export const m = (s: string) => s;
export function translate(lang: Lang, s: string, vars?: Record<string, string | number>): string {
  let out = lang === "id" ? (ID[s] ?? s) : s;
  for (const [k, v] of Object.entries(vars ?? {})) out = out.replaceAll(`{${k}}`, String(v));
  return out;
}
const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: "en", setLang: () => {} });
export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, set] = useState<Lang>("en");
  useEffect(() => { set(load<Lang>("lang", "en")); }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  return <Ctx.Provider value={{ lang, setLang: (l) => { set(l); save("lang", l); } }}>{children}</Ctx.Provider>;
}
export function useT() {
  const { lang, setLang } = useContext(Ctx);
  return { lang, setLang, t: (s: string, vars?: Record<string, string | number>) => translate(lang, s, vars) };
}
