"use client";

import Link from "next/link";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="mx-auto flex max-w-xl flex-col items-center justify-center px-4 py-24 text-center space-y-5">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-red-50 text-red-600">
        <AlertTriangle className="h-7 w-7" />
      </span>
      <div className="space-y-2">
        <p className="font-mono text-xs font-semibold uppercase tracking-widest text-red-600">
          Workspace Error
        </p>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Something unexpected interrupted rendering
        </h1>
        <p className="text-sm text-slate-600">
          {error.message || "Please try reloading this view."}
        </p>
      </div>
      <div className="flex flex-wrap justify-center gap-3">
        <button type="button" onClick={reset} className="btn-primary">
          <RefreshCw className="h-4 w-4" />
          Try Again
        </button>
        <Link href="/" className="btn-secondary">
          Return Home
        </Link>
      </div>
    </div>
  );
}
