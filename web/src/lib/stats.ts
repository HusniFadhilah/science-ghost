/** Small, seeded statistics used by the comparison views. */
export function median(v: number[]) { if (!v.length) return null; const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
export function mulberry(seed: number) { return () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
export function bootstrapMedian(v: number[], n = 2000, seed = 20261231): [number, number] | null {
  if (v.length < 5) return null;
  const r = mulberry(seed), out: number[] = [];
  for (let i = 0; i < n; i++) out.push(median(Array.from({ length: v.length }, () => v[Math.floor(r() * v.length)]))!);
  out.sort((a, b) => a - b);
  return [out[Math.floor(n * 0.025)], out[Math.floor(n * 0.975)]];
}
/** Two-sided Mann-Whitney U, normal approximation with tie correction; also returns Cliff's delta. */
export function mannWhitney(a: number[], b: number[]) {
  if (a.length < 5 || b.length < 5) return null;
  const all = [...a.map((x) => [x, 0]), ...b.map((x) => [x, 1])].sort((p, q) => p[0] - q[0]);
  let ra = 0, ties = 0;
  for (let i = 0; i < all.length; ) {
    let j = i; while (j < all.length && all[j][0] === all[i][0]) j++;
    const rank = (i + j + 1) / 2;
    for (let k = i; k < j; k++) if (all[k][1] === 0) ra += rank;
    ties += (j - i) ** 3 - (j - i);
    i = j;
  }
  const n1 = a.length, n2 = b.length, N = n1 + n2, u = ra - (n1 * (n1 + 1)) / 2;
  const sd = Math.sqrt(((n1 * n2) / 12) * (N + 1 - ties / (N * (N - 1))));
  if (!sd) return { p: 1, delta: 0 };
  const z = Math.max(0, Math.abs(u - (n1 * n2) / 2) - 0.5) / sd;
  const erfc = (x: number) => { const t = 1 / (1 + 0.5 * x); return t * Math.exp(-x * x - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277))))))))); };
  return { p: Math.min(1, erfc(z / Math.SQRT2)), delta: (2 * u) / (n1 * n2) - 1 };
}
