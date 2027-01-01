import Link from "next/link";
import { ArrowLeft, Compass } from "lucide-react";

export default function NotFound() {
  return (
    <div className="mx-auto flex max-w-xl flex-col items-center justify-center px-4 py-24 text-center space-y-5">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-forest-soft text-forest">
        <Compass className="h-7 w-7" />
      </span>
      <div className="space-y-2">
        <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
          404 · Route Not Found
        </p>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">
          This telemetry route doesn&apos;t exist
        </h1>
        <p className="text-sm text-slate-600">
          The page you requested may have moved. Head back to the GatiMetric overview or jump
          directly into the Buyer Advisor or Fleet Auditor.
        </p>
      </div>
      <div className="flex flex-wrap justify-center gap-3">
        <Link href="/" className="btn-primary">
          <ArrowLeft className="h-4 w-4" />
          Back to Overview
        </Link>
        <Link href="/compare" className="btn-secondary">
          Open Buyer Advisor
        </Link>
      </div>
    </div>
  );
}
