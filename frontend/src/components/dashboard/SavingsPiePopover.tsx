import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

interface SavingsPiePopoverProps {
  label: string;
  baseline: number;
  saved: number;
  unit: string;
}

export function SavingsPiePopover({
  label,
  baseline,
  saved,
  unit,
}: SavingsPiePopoverProps) {
  const [open, setOpen] = useState(false);

  const valid =
    Number.isFinite(baseline) &&
    Number.isFinite(saved) &&
    baseline > 0 &&
    saved > 0 &&
    saved <= baseline;

  if (!valid) {
    return (
      <span className="text-lg font-bold text-successGreen">
        {Number.isFinite(saved) ? `${saved.toLocaleString()} ${unit}` : "—"}
      </span>
    );
  }

  const remaining = Math.max(Number((baseline - saved).toFixed(2)), 0);
  const savedPct = ((saved / baseline) * 100).toFixed(1);
  const remainingPct = ((remaining / baseline) * 100).toFixed(1);

  const chartData = [
    { name: "Saved", value: saved, pct: savedPct },
    { name: "Remaining", value: remaining, pct: remainingPct },
  ];

  const COLORS = ["#239B75", "#82C5E5"];

  return (
    <div
      className="relative inline-block"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
        aria-expanded={open}
        aria-label={`View ${label} savings breakdown pie chart`}
        className="text-left group focus:outline-none"
      >
        <span className="text-lg font-bold text-successGreen underline decoration-seafoam decoration-2 underline-offset-4 group-hover:text-deepOcean transition-colors">
          {saved.toLocaleString()} {unit}
        </span>
        <span className="ml-1.5 text-[11px] font-medium text-ocean">
          ({savedPct}% saved)
        </span>
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.96 }}
            transition={{ duration: 0.16 }}
            className="z-50 absolute left-0 bottom-full mb-2 w-64 bg-card border border-borderSubtle rounded-2xl shadow-pill p-4 pointer-events-auto"
          >
            <div className="text-xs font-semibold text-ink mb-1">{label}</div>
            <div className="text-[11px] text-mutedInk mb-2">
              Baseline: {baseline.toLocaleString()} {unit}
            </div>

            <div className="h-36 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={chartData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={28}
                    outerRadius={50}
                    paddingAngle={2}
                  >
                    {chartData.map((entry, idx) => (
                      <Cell key={entry.name} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val, name) => [
                      `${Number(val ?? 0).toLocaleString()} ${unit}`,
                      String(name ?? ""),
                    ]}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>

            <div className="mt-1 space-y-1 text-[11px]">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-ink">
                  <span className="h-2.5 w-2.5 rounded-full bg-successGreen" />
                  Saved ({savedPct}%)
                </span>
                <span className="font-semibold text-successGreen">
                  {saved.toLocaleString()} {unit}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-ink">
                  <span className="h-2.5 w-2.5 rounded-full bg-skyOcean" />
                  Remaining ({remainingPct}%)
                </span>
                <span className="font-medium text-deepOcean">
                  {remaining.toLocaleString()} {unit}
                </span>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
