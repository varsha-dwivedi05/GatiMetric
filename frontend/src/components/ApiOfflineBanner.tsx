"use client";

import { RefreshCw, WifiOff } from "lucide-react";
import { useApp } from "./AuthContext";

export function ApiOfflineBanner() {
  const { apiState, retryHealth } = useApp();
  if (apiState !== "offline") return null;

  return (
    <div className="border-b border-amber-200 bg-amber-50/95">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs text-amber-900 sm:px-6">
        <span className="flex items-center gap-2 font-medium">
          <WifiOff className="h-3.5 w-3.5 text-amber-600 shrink-0" />
          GatiMetric backend API is temporarily unreachable. The interactive hero preview still
          works offline; live calculations will resume automatically once connected.
        </span>
        <button
          type="button"
          onClick={() => void retryHealth()}
          className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-white px-2.5 py-1 font-medium text-amber-900 hover:bg-amber-100/60 transition"
        >
          <RefreshCw className="h-3 w-3" />
          Retry
        </button>
      </div>
    </div>
  );
}
