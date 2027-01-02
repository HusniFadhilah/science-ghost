"use client";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ComposedChart, Tooltip, XAxis, YAxis } from "recharts";
import { useT } from "@/lib/i18n";
import type { Paper } from "@/lib/types";

const axis = { stroke: "#94A3B8", fontSize: 11 };
const tip = { contentStyle: { background: "#101827", border: "1px solid #24304a", color: "#F8FAFC" }, cursor: { fill: "#ffffff10" } };

export function YearChart({ yearly, retraction, onYear }: { yearly: Paper["yearly"]; retraction: string | null; onYear?: (y: string) => void }) {
  const { t } = useT();
  const data = Object.entries(yearly).map(([year, v]) => ({ year, ...v }));
  return (
    <div className="chart"><ResponsiveContainer>
      <BarChart data={data} onClick={(e) => e?.activeLabel != null && onYear?.(String(e.activeLabel))}>
        <CartesianGrid stroke="#1b2438" vertical={false} /><XAxis dataKey="year" {...axis} /><YAxis allowDecimals={false} width={32} {...axis} /><Tooltip {...tip} /><Legend />
        <Bar isAnimationActive={false} dataKey="pre" stackId="a" name={t("Before notice")} fill="#60A5FA" />
        <Bar isAnimationActive={false} dataKey="ambiguous" stackId="a" name={t("Date ambiguous")} fill="#94A3B8" />
        <Bar isAnimationActive={false} dataKey="post" stackId="a" name={t("After notice")} fill="#F87171" />
        {retraction && data.some((d) => d.year === retraction.slice(0, 4)) && <ReferenceLine x={retraction.slice(0, 4)} stroke="#FBBF24" strokeDasharray="4 3" />}
      </BarChart>
    </ResponsiveContainer></div>
  );
}
export function LineSeries({ data, x, lines, xLabel, domain }: { data: object[]; x: string; lines: { key: string; name: string; color: string; dash?: string; step?: boolean }[]; xLabel?: string; domain?: [number, number] }) {
  return (
    <div className="chart"><ResponsiveContainer>
      <LineChart data={data} margin={{ bottom: xLabel ? 14 : 0 }}>
        <CartesianGrid stroke="#1b2438" /><XAxis dataKey={x} type="number" domain={["dataMin", "dataMax"]} {...axis} label={xLabel ? { value: xLabel, position: "insideBottom", offset: -8, fill: "#94A3B8", fontSize: 11 } : undefined} /><YAxis width={40} domain={domain} {...axis} /><Tooltip {...tip} />
        {lines.map((l) => <Line isAnimationActive={false} key={l.key} dataKey={l.key} name={l.name} stroke={l.color} strokeDasharray={l.dash} type={l.step ? "stepAfter" : "linear"} dot={false} />)}
      </LineChart>
    </ResponsiveContainer></div>
  );
}
export function Calibration({ curve }: { curve: { predicted: number; observed: number }[] }) {
  const { t } = useT();
  const data = curve.map((c) => ({ ...c, ideal: c.predicted }));
  return (
    <div className="chart"><ResponsiveContainer>
      <ComposedChart data={data} margin={{ bottom: 14 }}>
        <CartesianGrid stroke="#1b2438" /><XAxis dataKey="predicted" type="number" domain={[0, 1]} {...axis} tickFormatter={(v) => v.toFixed(1)} label={{ value: t("Predicted probability"), position: "insideBottom", offset: -8, fill: "#94A3B8", fontSize: 11 }} /><YAxis domain={[0, 1]} width={32} {...axis} /><Tooltip {...tip} />
        <Line isAnimationActive={false} dataKey="ideal" name={t("Perfect calibration")} stroke="#94A3B8" strokeDasharray="4 4" dot={false} />
        <Scatter isAnimationActive={false} dataKey="observed" name={t("Observed share")} fill="#34D399" />
      </ComposedChart>
    </ResponsiveContainer></div>
  );
}
