"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Zap } from "lucide-react";

type HeroPowertrain = "Petrol" | "CNG" | "Hybrid" | "EV";

const UPLIFT_MIXED = 1.18;
const CHARGING_LOSS = 0.1;
const TD_LOSS = 0.15;

interface PowertrainSpec {
  id: HeroPowertrain;
  label: string;
  subtitle: string;
  accent: string;
  glow: string;
  particleColor: string;
  tailpipeBase: number;
  evKwh100: number;
  note: string;
}

const SPECS: Record<HeroPowertrain, PowertrainSpec> = {
  Petrol: {
    id: "Petrol",
    label: "Petrol",
    subtitle: "1.5L Compact SUV · 7.6 L/100km",
    accent: "#f87171",
    glow: "rgba(248, 113, 113, 0.30)",
    particleColor: "#fca5a5",
    tailpipeBase: 7.6 * 2.31 * 10, // 175.6 g/km
    evKwh100: 0,
    note: "Direct fossil tailpipe combustion at 2.31 kg CO₂/L (×1.18 mixed Indian traffic uplift).",
  },
  CNG: {
    id: "CNG",
    label: "CNG",
    subtitle: "1.2L Factory CNG · 4.7 kg/100km",
    accent: "#38bdf8",
    glow: "rgba(56, 189, 248, 0.28)",
    particleColor: "#7dd3fc",
    tailpipeBase: 4.7 * 2.69 * 10, // 126.4 g/km
    evKwh100: 0,
    note: "India GHG Program factor: 2.69 kg CO₂/kg CNG. Lower tailpipe CO₂ per km than petrol.",
  },
  Hybrid: {
    id: "Hybrid",
    label: "Hybrid",
    subtitle: "1.5L Strong Hybrid · 4.5 L/100km",
    accent: "#2dd4bf",
    glow: "rgba(45, 212, 191, 0.28)",
    particleColor: "#5eead4",
    tailpipeBase: 4.5 * 2.31 * 10, // 104.0 g/km
    evKwh100: 0,
    note: "Regenerative urban recovery slashes petrol burn without large battery manufacturing debt.",
  },
  EV: {
    id: "EV",
    label: "EV",
    subtitle: "Compact EV SUV · 14.5 kWh/100km",
    accent: "#34d399",
    glow: "rgba(52, 211, 153, 0.34)",
    particleColor: "#6ee7b7",
    tailpipeBase: 0,
    evKwh100: 14.5,
    note: "0 g/km tailpipe CO₂; indirect emissions scale directly with India's grid intensity.",
  },
};

function calcOperatingCo2(pt: HeroPowertrain, gridGco2: number, includeTd: boolean): number {
  const s = SPECS[pt];
  if (pt === "EV") {
    const wallKwhPerKm = (s.evKwh100 / 100) * (1 + CHARGING_LOSS);
    const busbarKwhPerKm = includeTd ? wallKwhPerKm / (1 - TD_LOSS) : wallKwhPerKm;
    return busbarKwhPerKm * gridGco2 * UPLIFT_MIXED;
  }
  return s.tailpipeBase * UPLIFT_MIXED;
}

export function HeroTelemetryScene() {
  const [selected, setSelected] = useState<HeroPowertrain>("EV");
  const [gridGco2, setGridGco2] = useState(675);
  const [includeTd, setIncludeTd] = useState(false);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const spec = SPECS[selected];
  const currentCo2 = useMemo(
    () => calcOperatingCo2(selected, gridGco2, includeTd),
    [selected, gridGco2, includeTd]
  );
  const petrolCo2 = useMemo(() => calcOperatingCo2("Petrol", gridGco2, includeTd), [gridGco2, includeTd]);
  const deltaPct = useMemo(
    () => Math.round(((currentCo2 - petrolCo2) / petrolCo2) * 100),
    [currentCo2, petrolCo2]
  );

  // Arc math for 220-degree precision SVG telemetry gauge (scale 0..250 g/km)
  const maxGauge = 250;
  const pct = Math.min(1, Math.max(0.02, currentCo2 / maxGauge));
  const r = 82;
  const cx = 110;
  const cy = 104;
  const startAngle = 155 * (Math.PI / 180);
  const sweep = 230 * (Math.PI / 180);
  const endTrackX = cx + r * Math.cos(startAngle + sweep);
  const endTrackY = cy + r * Math.sin(startAngle + sweep);
  const startX = cx + r * Math.cos(startAngle);
  const startY = cy + r * Math.sin(startAngle);
  const valAngle = startAngle + sweep * pct;
  const valX = cx + r * Math.cos(valAngle);
  const valY = cy + r * Math.sin(valAngle);
  const largeArcTrack = sweep > Math.PI ? 1 : 0;
  const largeArcVal = sweep * pct > Math.PI ? 1 : 0;

  // Lightweight Canvas 2D energy-stream particles reacting to powertrain & emissions rate
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const w = (canvas.width = 420);
    const h = (canvas.height = 76);

    const particles = Array.from({ length: 28 }, (_, i) => ({
      x: (i / 28) * w,
      y: h / 2 + (Math.sin(i * 1.9) * 16),
      speed: 0.45 + (i % 5) * 0.22,
      radius: 1.5 + (i % 3) * 0.9,
      phase: i * 0.7,
    }));

    let rafId = 0;
    const drawFrame = (t: number) => {
      ctx.clearRect(0, 0, w, h);

      // Baseline flow rail
      const grad = ctx.createLinearGradient(0, 0, w, 0);
      grad.addColorStop(0, "rgba(255,255,255,0.02)");
      grad.addColorStop(0.5, spec.glow);
      grad.addColorStop(1, "rgba(255,255,255,0.02)");
      ctx.strokeStyle = grad;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(10, h / 2);
      ctx.lineTo(w - 10, h / 2);
      ctx.stroke();

      const velocityMult = Math.max(0.35, Math.min(2.2, currentCo2 / 95));
      for (const p of particles) {
        if (!prefersReduced) {
          p.x += p.speed * velocityMult;
          if (p.x > w + 10) p.x = -10;
        }
        const waveY = h / 2 + Math.sin((t * 0.002 + p.phase)) * (selected === "EV" ? 9 : 14);
        const alpha = 0.2 + 0.65 * Math.sin((Math.max(0, Math.min(w, p.x)) / w) * Math.PI);
        ctx.fillStyle = spec.particleColor;
        ctx.globalAlpha = alpha;
        ctx.beginPath();
        ctx.arc(p.x, waveY, p.radius, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      if (!prefersReduced) {
        rafId = window.requestAnimationFrame(drawFrame);
      }
    };

    drawFrame(0);
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [selected, currentCo2, spec]);

  function handleMouseMove(e: React.MouseEvent<HTMLDivElement>) {
    if (typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    const dx = (e.clientX - (rect.left + rect.width / 2)) / (rect.width / 2);
    const dy = (e.clientY - (rect.top + rect.height / 2)) / (rect.height / 2);
    setTilt({ rx: -dy * 3.5, ry: dx * 4.5 });
  }

  return (
    <div
      className="relative"
      style={{ perspective: "1000px" }}
      onMouseMove={handleMouseMove}
      onMouseLeave={() => setTilt({ rx: 0, ry: 0 })}
    >
      <div
        className="relative overflow-hidden rounded-3xl border border-emerald-400/20 bg-[#0d1f19]/90 p-4 sm:p-5 shadow-[0_32px_80px_-24px_rgba(0,0,0,0.65)] backdrop-blur-xl transition-transform duration-200 ease-out"
        style={{
          transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
          boxShadow: `0 28px 70px -24px rgba(0,0,0,0.7), 0 0 60px -24px ${spec.glow}`,
        }}
      >
        {/* Top bar */}
        <div className="flex items-center justify-between border-b border-white/10 pb-2.5">
          <div>
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.2em] text-emerald-300/80">
              Interactive Preview
            </p>
            <p className="text-xs text-slate-300 mt-0.5">{spec.subtitle}</p>
          </div>
          <span className="rounded-full border border-emerald-400/25 bg-emerald-400/10 px-2.5 py-0.5 text-[10px] font-medium text-emerald-200">
            Compact SUV Sample
          </span>
        </div>

        {/* Powertrain Toggle */}
        <div className="mt-3 grid grid-cols-4 gap-1.5 rounded-xl border border-white/10 bg-black/25 p-1">
          {(["Petrol", "CNG", "Hybrid", "EV"] as HeroPowertrain[]).map((pt) => {
            const active = selected === pt;
            return (
              <button
                key={pt}
                type="button"
                onClick={() => setSelected(pt)}
                className={`rounded-lg py-1.5 text-xs font-semibold transition ${
                  active
                    ? "bg-white text-slate-950 shadow-sm"
                    : "text-slate-300 hover:bg-white/10 hover:text-white"
                }`}
              >
                {pt}
              </button>
            );
          })}
        </div>

        {/* SVG Precision Gauge */}
        <div className="relative mt-2.5 flex flex-col items-center">
          <svg
            viewBox="0 0 220 156"
            className="w-full max-w-[225px]"
            aria-label={`${selected} operating emissions ${currentCo2.toFixed(0)} gCO2 per km`}
          >
            <defs>
              <linearGradient id="gmArcGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor={spec.accent} stopOpacity="0.55" />
                <stop offset="100%" stopColor={spec.accent} stopOpacity="1" />
              </linearGradient>
            </defs>
            {/* Background Track */}
            <path
              d={`M ${startX} ${startY} A ${r} ${r} 0 ${largeArcTrack} 1 ${endTrackX} ${endTrackY}`}
              fill="none"
              stroke="rgba(255,255,255,0.12)"
              strokeWidth="12"
              strokeLinecap="round"
            />
            {/* Active Value Arc */}
            <path
              d={`M ${startX} ${startY} A ${r} ${r} 0 ${largeArcVal} 1 ${valX} ${valY}`}
              fill="none"
              stroke="url(#gmArcGrad)"
              strokeWidth="12"
              strokeLinecap="round"
              style={{ transition: "all 0.35s cubic-bezier(0.22, 1, 0.36, 1)" }}
            />
            {/* Center Numeric Readout */}
            <text
              x={cx}
              y={96}
              textAnchor="middle"
              fill="#f8fafc"
              className="font-mono font-bold"
              style={{ fontSize: "38px" }}
            >
              {Math.round(currentCo2)}
            </text>
            <text
              x={cx}
              y={117}
              textAnchor="middle"
              fill="#94a3b8"
              style={{ fontSize: "11px", letterSpacing: "0.08em" }}
            >
              gCO₂ / km operating
            </text>
            <text
              x={cx}
              y={136}
              textAnchor="middle"
              fill={deltaPct < 0 ? "#34d399" : deltaPct === 0 ? "#94a3b8" : "#fca5a5"}
              className="font-mono font-semibold"
              style={{ fontSize: "11px" }}
            >
              {selected === "Petrol"
                ? "Segment Baseline"
                : `${deltaPct > 0 ? "+" : ""}${deltaPct}% vs Petrol SUV`}
            </text>
          </svg>

          {/* Animated energy stream canvas */}
          <canvas
            ref={canvasRef}
            className="mt-1 h-[40px] w-full rounded-xl border border-white/5 bg-black/20"
            aria-hidden="true"
          />
        </div>

        {/* Grid Slider + Loss Toggle */}
        <div className="mt-3 space-y-2 rounded-2xl border border-white/10 bg-white/[0.04] p-3">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="flex items-center gap-1.5 font-medium text-emerald-200">
              <Zap className="h-3.5 w-3.5" />
              India Grid Intensity
            </span>
            <span className="font-mono font-semibold text-white tabular-nums">
              {gridGco2} gCO₂/kWh
            </span>
          </div>
          <input
            type="range"
            min={45}
            max={950}
            step={5}
            value={gridGco2}
            onChange={(e) => setGridGco2(Number(e.target.value))}
            aria-label="India electricity grid intensity in gCO2 per kWh"
            className="w-full accent-emerald-400 cursor-pointer"
          />
          <div className="flex flex-wrap items-center justify-between gap-2 text-[10px]">
            <div className="flex gap-1.5">
              {[
                { label: "Solar 45", v: 45 },
                { label: "FY25–26 675", v: 675 },
                { label: "FY24–25 710", v: 710 },
                { label: "Coal 850", v: 850 },
              ].map((p) => (
                <button
                  key={p.v}
                  type="button"
                  onClick={() => setGridGco2(p.v)}
                  className={`rounded-md px-2 py-0.5 font-mono transition ${
                    gridGco2 === p.v
                      ? "bg-emerald-400 text-slate-950 font-semibold"
                      : "bg-white/10 text-slate-300 hover:bg-white/20"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
            <label className="inline-flex items-center gap-1.5 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={includeTd}
                onChange={(e) => setIncludeTd(e.target.checked)}
                className="h-3 w-3 rounded accent-emerald-400"
              />
              +15% grid loss
            </label>
          </div>
        </div>

        <div className="mt-3 flex items-center justify-between gap-3 text-[11px] text-slate-400">
          <span className="leading-snug">{spec.note}</span>
          <Link
            href={`/compare?segment=SUV&grid=${gridGco2}&td=${includeTd ? "1" : "0"}`}
            className="inline-flex items-center gap-1 whitespace-nowrap font-semibold text-emerald-300 hover:text-emerald-200 transition"
          >
            Compare full details
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
      </div>
    </div>
  );
}
