"use client";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { fetchData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import type { Paper, Summary } from "@/lib/types";

/** Every point is a real record. Angle = publication date, coral tick = retraction notice date. */
export function Universe({ corpus }: { corpus: Summary[] }) {
  const { t } = useT();
  const ref = useRef<HTMLCanvasElement>(null);
  const router = useRouter();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [hover, setHover] = useState("");
  useEffect(() => {
    let on = true;
    const chosen = corpus.filter((p) => p.showcase).sort((a, b) => a.metrics.counted - b.metrics.counted).slice(0, 5);
    Promise.all(chosen.map((p) => fetchData<Paper>(`papers/${p.id}.json`))).then((d) => on && setPapers(d), () => {});
    return () => { on = false; };
  }, [corpus]);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !papers.length) return;
    const ctx = canvas.getContext("2d")!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const t0 = Date.parse("2000-01-01"), t1 = Date.parse(papers[0].observed);
    const angle = (d: string | null) => -Math.PI / 2 + Math.max(0, Math.min(1, (Date.parse(d ?? "2000-01-01") - t0) / (t1 - t0))) * Math.PI * 1.85;
    let w = 0, h = 0, frame = 0, points: { x: number; y: number; r: number; label: string; href: string }[] = [], mouse: [number, number] | null = null;
    const size = () => { w = canvas.clientWidth; h = canvas.clientHeight; const d = devicePixelRatio || 1; canvas.width = w * d; canvas.height = h * d; ctx.setTransform(d, 0, 0, d, 0, 0); };
    size();
    const draw = (time: number) => {
      ctx.clearRect(0, 0, w, h);
      points = [];
      const narrow = w < 600;
      const slots = narrow ? [[0.28, 0.17], [0.72, 0.335], [0.28, 0.5], [0.72, 0.665], [0.28, 0.83]] : [[0.16, 0.34], [0.36, 0.68], [0.55, 0.3], [0.74, 0.7], [0.88, 0.32]];
      const R = Math.min(w / (narrow ? 4.4 : 9.5), h / (narrow ? 8 : 4));
      papers.slice(0, slots.length).forEach((p, i) => {
        const cx = slots[i][0] * w, cy = slots[i][1] * h, drift = still ? 0 : time / 40000 * (i % 2 ? 1 : -1);
        const step = Math.max(1, Math.ceil(p.nodes.length / 110));
        for (let k = 0; k < p.nodes.length; k += step) {
          const n = p.nodes[k];
          const jitter = ((k * 2654435761) % 97) / 97, a = angle(n[3]) + Math.sin(drift + k) * 0.015, r = R * (0.55 + jitter * 0.55);
          const x = cx + r * Math.cos(a), y = cy + r * Math.sin(a), post = n[9] === "post";
          ctx.strokeStyle = post ? "rgba(248,113,113,.13)" : "rgba(96,165,250,.13)";
          ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(cx, cy); ctx.stroke();
          ctx.fillStyle = "#60A5FA"; ctx.globalAlpha = post ? 0.95 : 0.5;
          ctx.beginPath(); ctx.arc(x, y, post ? 2.1 : 1.6, 0, 7); ctx.fill(); ctx.globalAlpha = 1;
          points.push({ x, y, r: 4, label: n[2], href: `/network/?id=${p.id}` });
          if (!still && k % (step * 13) === 0) { const u = (time / 3500 + jitter) % 1; ctx.fillStyle = "#F8FAFC"; ctx.fillRect(x + (cx - x) * u - 0.8, y + (cy - y) * u - 0.8, 1.6, 1.6); }
        }
        const ra = angle(p.retraction);
        ctx.strokeStyle = "rgba(248,113,113,.45)"; ctx.beginPath(); ctx.arc(cx, cy, R * 1.17, -Math.PI / 2, ra); ctx.stroke();
        ctx.strokeStyle = "#F87171"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(cx + R * 1.07 * Math.cos(ra), cy + R * 1.07 * Math.sin(ra)); ctx.lineTo(cx + R * 1.28 * Math.cos(ra), cy + R * 1.28 * Math.sin(ra)); ctx.stroke(); ctx.lineWidth = 1;
        ctx.fillStyle = "#F87171"; ctx.shadowColor = "#F87171"; ctx.shadowBlur = 14; ctx.beginPath(); ctx.arc(cx, cy, 6, 0, 7); ctx.fill(); ctx.shadowBlur = 0;
        ctx.fillStyle = "#94A3B8"; ctx.font = "10px 'JetBrains Mono', monospace"; ctx.textAlign = "center"; ctx.fillText(`${p.retraction?.slice(0, 4)}`, cx, cy + 20);
        points.push({ x: cx, y: cy, r: 12, label: p.title, href: `/publication/?id=${p.id}` });
      });
      if (!still) frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    const find = (e: MouseEvent) => { const b = canvas.getBoundingClientRect(); mouse = [e.clientX - b.left, e.clientY - b.top]; return [...points].reverse().find((p) => Math.hypot(p.x - mouse![0], p.y - mouse![1]) <= p.r); };
    const move = (e: MouseEvent) => setHover(find(e)?.label ?? "");
    const click = (e: MouseEvent) => { const p = find(e); if (p) router.push(p.href); };
    const resize = () => { size(); if (still) draw(0); };
    canvas.addEventListener("mousemove", move); canvas.addEventListener("click", click); addEventListener("resize", resize);
    return () => { cancelAnimationFrame(frame); canvas.removeEventListener("mousemove", move); canvas.removeEventListener("click", click); removeEventListener("resize", resize); };
  }, [papers, router]);

  return (
    <figure style={{ margin: 0 }}>
      <canvas ref={ref} className="universe" role="img" aria-label={t("Citation universe: five documented retraction cases with their directly citing publications. The same cases are listed below.")} />
      <figcaption className="note" aria-live="polite">{hover || t("Five documented cases. Points are citing publications (brighter: after the notice). Clockwise is later; the coral tick marks the retraction date.")}</figcaption>
    </figure>
  );
}
