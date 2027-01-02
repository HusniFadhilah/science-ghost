"use client";
import { useState } from "react";
import { useT } from "@/lib/i18n";
import { readFile } from "@/lib/readfile";

export function FileInput({ accept, onText }: { accept: string; onText: (text: string, name: string) => void }) {
  const { t } = useT();
  const [msg, setMsg] = useState("");
  return (
    <span className="row wrap">
      <label>{t("File ({types}), up to 20 MB", { types: accept })}
        <input type="file" accept={accept} onChange={async (e) => {
          const file = e.target.files?.[0];
          if (!file) return;
          setMsg(t("Reading file on this device…"));
          try { onText(await readFile(file), file.name); setMsg(""); }
          catch (err) {
            const code = err instanceof Error ? err.message : "";
            setMsg(code === "too_large" ? t("The file is larger than 20 MB.") : code === "no_text" ? t("This PDF has no extractable text. Scanned pages are not supported.") : t("The file could not be read."));
          }
        }} />
      </label>
      {msg && <span className="note" role="alert">{msg}</span>}
    </span>
  );
}
