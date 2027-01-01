import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  BarChart3,
  Bike,
  Car,
  CheckCircle2,
  Cpu,
  FileSpreadsheet,
  Gauge,
  ShieldCheck,
  Truck,
  Zap,
} from "lucide-react";
import { HeroTelemetryScene } from "@/components/HeroTelemetryScene";
import { Reveal } from "@/components/Reveal";

export default function HomePage() {
  return (
    <div>
      {/* Screen 1 — Hero + Interactive Preview (tight beneath navbar) */}
      <section className="hero-atmosphere relative snap-start overflow-hidden border-b border-emerald-950/80 text-slate-100">
        <div className="hero-grid-overlay pointer-events-none absolute inset-0 opacity-70" />
        <div className="relative mx-auto flex max-w-7xl flex-col px-6 pt-5 pb-8 sm:px-8 sm:pt-7 sm:pb-10 lg:px-10 lg:pt-8 lg:pb-8">
          <div className="grid gap-8 lg:grid-cols-12 lg:items-start lg:gap-12">
            <div className="lg:col-span-6 space-y-5 lg:pt-3 animate-fade-up">
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-400/30 bg-emerald-500/10 px-3.5 py-1.5 text-xs font-medium text-emerald-200">
                <Zap className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                Built with India&apos;s official electricity data (FY 2025–26)
              </div>

              <h1 className="text-4xl font-bold tracking-tight text-white sm:text-5xl lg:text-[3.3rem] leading-[1.08]">
                Know what a vehicle really emits before you{" "}
                <span className="text-emerald-300">buy or switch.</span>
              </h1>

              <p className="text-base sm:text-lg text-slate-300 leading-relaxed max-w-xl">
                Compare Petrol, CNG, Hybrid, and EV emissions and yearly fuel costs side by side —
                whether you have exact mileage or just basic vehicle details.
              </p>

              <div className="flex flex-wrap gap-3 pt-1">
                <Link
                  href="/compare"
                  className="inline-flex items-center gap-2 rounded-xl bg-emerald-400 px-5 py-3 text-sm font-semibold text-slate-950 shadow-lg shadow-emerald-950/40 hover:bg-emerald-300 transition"
                >
                  Compare Vehicles
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/fleet"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/5 px-5 py-3 text-sm font-semibold text-white hover:bg-white/10 transition"
                >
                  Audit a Fleet CSV
                </Link>
              </div>

              <p className="text-xs text-slate-400 leading-relaxed max-w-lg">
                Powered by official Indian energy factors and 57 editable vehicle presets.{" "}
                <Link href="/model-card" className="text-emerald-300/90 hover:text-emerald-200 underline underline-offset-2">
                  View data sources &amp; accuracy
                </Link>
              </p>

              <div className="grid grid-cols-3 gap-6 border-t border-white/10 pt-5 max-w-lg">
                <div className="space-y-0.5">
                  <p className="font-mono text-2xl font-bold text-white tabular-nums">675</p>
                  <p className="text-xs text-slate-400">gCO₂ per kWh in India</p>
                </div>
                <div className="space-y-0.5">
                  <p className="font-mono text-2xl font-bold text-emerald-300 tabular-nums">57</p>
                  <p className="text-xs text-slate-400">Indian vehicle presets</p>
                </div>
                <div className="space-y-0.5">
                  <p className="font-mono text-2xl font-bold text-white tabular-nums">~90%</p>
                  <p className="text-xs text-slate-400">Expected range accuracy</p>
                </div>
              </div>
            </div>

            <div className="lg:col-span-6 animate-fade-up" style={{ animationDelay: "120ms" }}>
              <HeroTelemetryScene />
            </div>
          </div>

          <div className="mt-7 flex justify-center">
            <a
              href="#tools"
              className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-slate-300 hover:bg-white/10 hover:text-white transition"
            >
              Scroll to explore
              <ArrowDown className="h-3.5 w-3.5 text-emerald-300" />
            </a>
          </div>
        </div>
      </section>

      {/* Screen 2 — Choose What You Need */}
      <section
        id="tools"
        className="snap-start border-b border-line bg-canvas"
      >
        <div className="mx-auto w-full max-w-7xl px-6 py-16 sm:px-8 lg:px-10 lg:py-20">
          <Reveal>
            <div className="space-y-8">
              <div className="max-w-2xl space-y-2">
                <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
                  Choose What You Need
                </p>
                <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
                  Simple tools for everyday buyers, fleets, and reviewers
                </h2>
              </div>

              <div className="grid gap-6 md:grid-cols-3">
                <Link href="/compare" className="card-interactive p-7 flex flex-col justify-between group">
                  <div className="space-y-4">
                    <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-forest-soft text-forest">
                      <Car className="h-5 w-5" />
                    </span>
                    <h3 className="text-lg font-semibold text-slate-900">Buying a Vehicle</h3>
                    <p className="text-sm text-slate-600 leading-relaxed">
                      Compare Petrol, Diesel, CNG, Hybrid, and EV running costs and emissions using
                      your yearly driving, fuel prices, and electricity source.
                    </p>
                    <div className="space-y-2 rounded-xl border border-line bg-canvas p-3.5 text-[11px] font-mono">
                      <div className="flex items-center gap-2">
                        <span className="w-12 text-slate-500">Petrol</span>
                        <div className="h-2 flex-1 rounded-full bg-slate-200 overflow-hidden"><div className="h-full w-[88%] rounded-full bg-rose-400" /></div>
                        <span className="text-slate-700">207</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="w-12 text-slate-500">Hybrid</span>
                        <div className="h-2 flex-1 rounded-full bg-slate-200 overflow-hidden"><div className="h-full w-[52%] rounded-full bg-teal-500" /></div>
                        <span className="text-slate-700">123</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="w-12 text-slate-500">EV</span>
                        <div className="h-2 flex-1 rounded-full bg-slate-200 overflow-hidden"><div className="h-full w-[54%] rounded-full bg-emerald-500" /></div>
                        <span className="text-slate-700">127</span>
                      </div>
                    </div>
                  </div>
                  <div className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-forest">
                    Compare options
                    <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" />
                  </div>
                </Link>

                <Link href="/fleet" className="card-interactive p-7 flex flex-col justify-between group">
                  <div className="space-y-4">
                    <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-tealbrand-soft text-tealbrand">
                      <FileSpreadsheet className="h-5 w-5" />
                    </span>
                    <h3 className="text-lg font-semibold text-slate-900">Managing a Fleet</h3>
                    <p className="text-sm text-slate-600 leading-relaxed">
                      Upload a vehicle spreadsheet — even with missing mileage. Spot bad entries,
                      see which vehicles to replace first, and download a clean PDF summary.
                    </p>
                    <div className="grid grid-cols-3 gap-2 rounded-xl border border-line bg-canvas p-3.5 text-center">
                      <div>
                        <p className="font-mono text-sm font-bold text-slate-900">20</p>
                        <p className="text-[10px] text-slate-500">Demo rows</p>
                      </div>
                      <div className="border-x border-line">
                        <p className="font-mono text-sm font-bold text-amber-600">Flags</p>
                        <p className="text-[10px] text-slate-500">Bad logs</p>
                      </div>
                      <div>
                        <p className="font-mono text-sm font-bold text-forest">PDF</p>
                        <p className="text-[10px] text-slate-500">1-click export</p>
                      </div>
                    </div>
                  </div>
                  <div className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-tealbrand">
                    Audit a fleet
                    <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" />
                  </div>
                </Link>

                <Link href="/model-card" className="card-interactive p-7 flex flex-col justify-between group">
                  <div className="space-y-4">
                    <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-slate-800">
                      <BarChart3 className="h-5 w-5" />
                    </span>
                    <h3 className="text-lg font-semibold text-slate-900">How It&apos;s Tested</h3>
                    <p className="text-sm text-slate-600 leading-relaxed">
                      See exact accuracy scores, charts, data sources, and known limitations in one
                      transparent technical report.
                    </p>
                    <div className="grid grid-cols-3 gap-2 rounded-xl border border-line bg-canvas p-3.5 text-center">
                      <div>
                        <p className="font-mono text-sm font-bold text-slate-900">10k+</p>
                        <p className="text-[10px] text-slate-500">Real cars</p>
                      </div>
                      <div className="border-x border-line">
                        <p className="font-mono text-sm font-bold text-tealbrand">90.4%</p>
                        <p className="text-[10px] text-slate-500">Range hit</p>
                      </div>
                      <div>
                        <p className="font-mono text-sm font-bold text-slate-900">6</p>
                        <p className="text-[10px] text-slate-500">Models</p>
                      </div>
                    </div>
                  </div>
                  <div className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-slate-800">
                    View report
                    <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" />
                  </div>
                </Link>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Screen 2.5 — Who It Helps & How It Works (Visual Story) */}
      <section className="snap-start border-b border-line bg-white">
        <div className="mx-auto w-full max-w-7xl px-6 py-16 sm:px-8 lg:px-10 lg:py-20 space-y-12">
          <Reveal>
            <div className="max-w-2xl space-y-2">
              <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
                Who It Helps &amp; How It Works
              </p>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
                Clear answers in three simple steps
              </h2>
            </div>
          </Reveal>

          <div className="grid gap-8 lg:grid-cols-3">
            <Reveal delayMs={40}>
              <div className="card overflow-hidden h-full flex flex-col">
                <div className="aspect-[16/9] w-full overflow-hidden bg-canvas border-b border-line">
                  <img
                    src="/images/buyer-advisor.jpg"
                    alt="Comparing a petrol SUV and an electric SUV charging with solar power"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="p-6 space-y-3 flex-1 flex flex-col justify-between">
                  <div className="space-y-2">
                    <span className="inline-block rounded-full bg-forest-soft px-2.5 py-0.5 text-[11px] font-semibold text-forest">
                      For Families &amp; Buyers
                    </span>
                    <h3 className="text-lg font-semibold text-slate-900">
                      Pick the right car for your driving
                    </h3>
                    <p className="text-sm text-slate-600 leading-relaxed">
                      1. Choose your car segment or Indian model preset.<br />
                      2. Enter yearly km and local fuel or power prices.<br />
                      3. See yearly ₹ savings and CO₂ payback clearly.
                    </p>
                  </div>
                  <Link
                    href="/compare"
                    className="pt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-forest hover:underline"
                  >
                    Try Buyer Advisor <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </Reveal>

            <Reveal delayMs={80}>
              <div className="card overflow-hidden h-full flex flex-col">
                <div className="aspect-[16/9] w-full overflow-hidden bg-canvas border-b border-line">
                  <img
                    src="/images/fleet-audit.jpg"
                    alt="Small Indian commercial fleet of vans, taxi, and electric auto-rickshaw"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="p-6 space-y-3 flex-1 flex flex-col justify-between">
                  <div className="space-y-2">
                    <span className="inline-block rounded-full bg-tealbrand-soft px-2.5 py-0.5 text-[11px] font-semibold text-tealbrand">
                      For Small Fleets &amp; Operators
                    </span>
                    <h3 className="text-lg font-semibold text-slate-900">
                      Know which vehicles to upgrade first
                    </h3>
                    <p className="text-sm text-slate-600 leading-relaxed">
                      1. Upload your vehicle list (missing mileage is fine).<br />
                      2. Spot unusual entries automatically.<br />
                      3. Download a ranked upgrade plan &amp; PDF summary.
                    </p>
                  </div>
                  <Link
                    href="/fleet"
                    className="pt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-tealbrand hover:underline"
                  >
                    Try Fleet Audit <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </Reveal>

            <Reveal delayMs={120}>
              <div className="card overflow-hidden h-full flex flex-col">
                <div className="aspect-[16/9] w-full overflow-hidden bg-canvas border-b border-line">
                  <img
                    src="/images/grid-flow.jpg"
                    alt="Solar panels and power grid connecting to electric car and scooter"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="p-6 space-y-3 flex-1 flex flex-col justify-between">
                  <div className="space-y-2">
                    <span className="inline-block rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
                      How It Stays Honest
                    </span>
                    <h3 className="text-lg font-semibold text-slate-900">
                      EVs counted with real electricity data
                    </h3>
                    <p className="text-sm text-slate-600 leading-relaxed">
                      1. Fuel cars use actual mileage whenever provided.<br />
                      2. EVs count India&apos;s power-grid emissions, not zero.<br />
                      3. Every assumption can be adjusted by you.
                    </p>
                  </div>
                  <Link
                    href="/estimate"
                    className="pt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-700 hover:underline"
                  >
                    Estimate one vehicle <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </Reveal>
          </div>
        </div>
      </section>

      {/* Screen 3 — How Calculations Work */}
      <section
        id="methods"
        className="snap-start border-b border-line bg-canvas"
      >
        <div className="mx-auto w-full max-w-7xl px-6 py-16 sm:px-8 lg:px-10 lg:py-20">
          <Reveal delayMs={60}>
            <div className="space-y-8">
              <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-5">
                <div className="max-w-2xl space-y-2">
                  <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
                    How Calculations Work
                  </p>
                  <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
                    We use the simplest honest method for every vehicle
                  </h2>
                </div>
                <Link href="/estimate" className="btn-secondary shrink-0">
                  <Gauge className="h-4 w-4" />
                  Try Estimator
                </Link>
              </div>

              <div className="grid gap-5 sm:grid-cols-2">
                <div className="rounded-2xl border border-line bg-canvas p-6 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5 text-forest font-semibold text-base">
                      <CheckCircle2 className="h-4 w-4 shrink-0" />
                      When mileage is known
                    </div>
                    <span className="rounded-full bg-forest-soft px-2.5 py-0.5 font-mono text-[11px] font-semibold text-forest">
                      Direct fuel math
                    </span>
                  </div>
                  <p className="text-sm text-slate-600 leading-relaxed">
                    We calculate emissions directly from fuel burned (Petrol, Diesel, CNG, or E20)
                    and flag any reported numbers that look unusually off.
                  </p>
                  <p className="rounded-lg bg-white border border-line px-3 py-2 font-mono text-xs text-slate-700">
                    Example: 7.6 L/100km Petrol → <span className="font-semibold text-slate-900">176 gCO₂/km</span>
                  </p>
                </div>

                <div className="rounded-2xl border border-line bg-canvas p-6 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5 text-tealbrand font-semibold text-base">
                      <Cpu className="h-4 w-4 shrink-0" />
                      When mileage is missing
                    </div>
                    <span className="rounded-full bg-tealbrand-soft px-2.5 py-0.5 font-mono text-[11px] font-semibold text-tealbrand">
                      Range estimate
                    </span>
                  </div>
                  <p className="text-sm text-slate-600 leading-relaxed">
                    For cars, our model estimates emissions from engine size, cylinders, gearbox,
                    and body type — and shows a realistic range instead of a single guess.
                  </p>
                  <p className="rounded-lg bg-white border border-line px-3 py-2 font-mono text-xs text-slate-700">
                    Example: 1.5L SUV (no mileage) → <span className="font-semibold text-slate-900">point + ~90% range</span>
                  </p>
                </div>

                <div className="rounded-2xl border border-line bg-canvas p-6 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5 text-emerald-700 font-semibold text-base">
                      <Zap className="h-4 w-4 shrink-0" />
                      For electric vehicles
                    </div>
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-emerald-700">
                      Power-grid based
                    </span>
                  </div>
                  <p className="text-sm text-slate-600 leading-relaxed">
                    EVs have zero tailpipe smoke, so we count emissions from the electricity used to
                    charge them — including optional power-line and charging losses.
                  </p>
                  <p className="rounded-lg bg-white border border-line px-3 py-2 font-mono text-xs text-slate-700">
                    Example: 14.5 kWh/100km @ 675 → <span className="font-semibold text-slate-900">108 gCO₂/km</span>
                  </p>
                </div>

                <div className="rounded-2xl border border-line bg-canvas p-6 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5 text-sky-700 font-semibold text-base">
                      <Bike className="h-4 w-4 shrink-0" />
                      For bikes, autos &amp; small vans
                    </div>
                    <span className="rounded-full bg-sky-50 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-sky-700">
                      Reference table
                    </span>
                  </div>
                  <p className="text-sm text-slate-600 leading-relaxed">
                    Instead of guessing from car data, two-wheelers, three-wheelers, and light vans
                    use published Indian reference averages that you can adjust.
                  </p>
                  <p className="rounded-lg bg-white border border-line px-3 py-2 font-mono text-xs text-slate-700">
                    Example: 125cc bike → <span className="font-semibold text-slate-900">29–35 gCO₂/km</span>
                  </p>
                </div>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Screen 4 — Electricity Baseline + Workspace */}
      <section
        id="grid"
        className="snap-start bg-white"
      >
        <div className="mx-auto w-full max-w-7xl px-6 py-16 sm:px-8 lg:px-10 lg:py-20">
          <Reveal delayMs={100}>
            <div className="grid gap-6 lg:gap-8 lg:grid-cols-12 items-stretch">
              <div className="card p-8 sm:p-10 lg:col-span-7 flex flex-col justify-between space-y-6">
                <div className="space-y-3">
                  <div className="inline-flex items-center gap-2 rounded-full bg-forest-soft px-3 py-1 text-xs font-semibold text-forest">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    Honest Electricity Data
                  </div>
                  <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
                    Why EV emissions depend on how power is made
                  </h2>
                  <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                    An EV charged on India&apos;s national power grid produces about{" "}
                    <span className="font-mono font-semibold text-slate-900">675 gCO₂</span> for
                    every unit (kWh) of electricity generated. Cleaner electricity slashes EV
                    emissions dramatically:
                  </p>
                </div>

                {/* Visual horizontal bar comparison */}
                <div className="space-y-3 rounded-xl border border-line bg-canvas p-5 text-xs">
                  {[
                    { label: "FY 2024–25 National", val: 710, pct: "94%", color: "bg-slate-400" },
                    { label: "FY 2025–26 National", val: 675, pct: "89%", color: "bg-tealbrand" },
                    { label: "Solar-Assisted Home", val: 220, pct: "29%", color: "bg-emerald-500" },
                    { label: "100% Renewable Tariff", val: 45, pct: "6%", color: "bg-forest" },
                  ].map((row) => (
                    <div key={row.label} className="grid grid-cols-12 items-center gap-3">
                      <span className="col-span-5 sm:col-span-4 font-medium text-slate-700">
                        {row.label}
                      </span>
                      <div className="col-span-5 sm:col-span-6 h-2.5 rounded-full bg-slate-200 overflow-hidden">
                        <div className={`h-full rounded-full ${row.color}`} style={{ width: row.pct }} />
                      </div>
                      <span className="col-span-2 text-right font-mono font-semibold text-slate-900 tabular-nums">
                        {row.val}
                      </span>
                    </div>
                  ))}
                  <p className="pt-1 text-[11px] text-slate-500">
                    Units: gCO₂ per kWh. National values from India&apos;s Central Electricity Authority (CEA);
                    solar &amp; green rows are illustrative presets.
                  </p>
                </div>
              </div>

              <div className="card p-8 sm:p-10 lg:col-span-5 flex flex-col justify-between bg-gradient-to-br from-white to-emerald-50/40 space-y-6">
                <div className="space-y-4">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-forest text-white">
                    <Truck className="h-5 w-5" />
                  </span>
                  <h3 className="text-2xl font-bold tracking-tight text-slate-900">
                    No sign-up needed to start
                  </h3>
                  <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                    Use every calculator and audit tool right away. Sign in only when you want to
                    save your work.
                  </p>
                  <ul className="space-y-3 text-sm text-slate-600 pt-1">
                    <li className="flex items-center gap-2.5">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-forest" />
                      Save fleet audits and comparisons
                    </li>
                    <li className="flex items-center gap-2.5">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-forest" />
                      Track changes over time
                    </li>
                    <li className="flex items-center gap-2.5">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-forest" />
                      Download clean PDF reports
                    </li>
                  </ul>
                </div>
                <div className="flex flex-wrap gap-3 pt-2">
                  <Link href="/estimate" className="btn-primary">
                    Open Estimator
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link href="/history" className="btn-secondary">
                    Workspace
                  </Link>
                </div>
              </div>
            </div>
          </Reveal>
        </div>
      </section>
    </div>
  );
}
