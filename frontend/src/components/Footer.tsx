import Link from "next/link";
import { GatiMetricLogo } from "./GatiMetricLogo";

export function Footer() {
  return (
    <footer className="border-t border-line bg-white">
      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-6 py-10 text-xs text-slate-500 sm:flex-row sm:items-start sm:justify-between sm:px-8 lg:px-10">
        <div className="space-y-2 max-w-xl">
          <div className="flex items-center gap-2">
            <GatiMetricLogo className="h-6 w-6" />
            <span className="text-sm font-semibold text-slate-900">
              GatiMetric — India Vehicle Carbon Intelligence
            </span>
          </div>
          <p className="leading-relaxed">
            National grid baseline: Central Electricity Authority (CEA) v22.0 FY 2025–26 weighted
            average (675 gCO₂/kWh; OM 963, BM 446, CM 705). Fuel factors: IPCC 2006 &amp; India GHG
            Program. Non-4W profiles use 2015 reference factors. All assumptions remain transparent
            and user-editable.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-5 font-medium text-slate-600">
          <Link href="/estimate" className="hover:text-forest transition">
            Estimator
          </Link>
          <Link href="/compare" className="hover:text-forest transition">
            Buyer Advisor
          </Link>
          <Link href="/fleet" className="hover:text-forest transition">
            Fleet Auditor
          </Link>
          <Link href="/history" className="hover:text-forest transition">
            Workspace
          </Link>
          <Link href="/model-card" className="hover:text-forest transition">
            Model Card
          </Link>
        </div>
      </div>
    </footer>
  );
}
