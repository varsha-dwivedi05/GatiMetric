"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  FileDown,
  FileSpreadsheet,
  Loader2,
  Lock,
  Scale,
  Trash2,
  TrendingDown,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useApp } from "@/components/AuthContext";
import {
  SavedAuditSummary,
  SavedComparisonSummary,
  TrendPoint,
  deleteSavedAudit,
  deleteSavedComparison,
  downloadAuthenticatedPdf,
  fetchAuditTrends,
  fetchSavedAudits,
  fetchSavedComparisons,
  formatINR,
} from "@/lib/api";

export default function WorkspaceHistoryPage() {
  const { user, authLoading, openAuthModal } = useApp();
  const [audits, setAudits] = useState<SavedAuditSummary[]>([]);
  const [comparisons, setComparisons] = useState<SavedComparisonSummary[]>([]);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const [a, c, t] = await Promise.all([
        fetchSavedAudits(),
        fetchSavedComparisons(),
        fetchAuditTrends(),
      ]);
      setAudits(a.items);
      setComparisons(c.items);
      setTrends(t.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load saved workspace.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      void loadWorkspace();
    } else {
      setAudits([]);
      setComparisons([]);
      setTrends([]);
    }
  }, [user, loadWorkspace]);

  if (authLoading) {
    return (
      <div className="flex items-center justify-center py-24 text-sm text-slate-500 gap-2">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading workspace...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-14 sm:px-6 space-y-8">
        <div className="card p-8 sm:p-10 text-center space-y-5">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-forest-soft text-forest">
            <Lock className="h-6 w-6" />
          </span>
          <div className="space-y-2 max-w-xl mx-auto">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
              Saved Workspace &amp; Trend History
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">
              Every calculator in GatiMetric stays 100% open in guest mode. Create an optional free
              account to save fleet audits, bookmark buyer comparisons, track total emissions trends
              over time, and download executive vector PDF reports.
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-3">
            <button
              type="button"
              onClick={() => openAuthModal("login")}
              className="btn-primary px-5"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => openAuthModal("register")}
              className="btn-secondary px-5"
            >
              Create Account
            </button>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="card p-5 space-y-2">
            <FileSpreadsheet className="h-5 w-5 text-tealbrand" />
            <h2 className="text-sm font-semibold text-slate-900">Saved Fleet Audits</h2>
            <p className="text-xs text-slate-600">
              Keep snapshots across quarters and grid intensity updates.
            </p>
          </div>
          <div className="card p-5 space-y-2">
            <TrendingDown className="h-5 w-5 text-forest" />
            <h2 className="text-sm font-semibold text-slate-900">Emissions Trend Tracking</h2>
            <p className="text-xs text-slate-600">
              Visualize fleet tCO₂/yr reductions as vehicles electrify over time.
            </p>
          </div>
          <div className="card p-5 space-y-2">
            <FileDown className="h-5 w-5 text-sky-700" />
            <h2 className="text-sm font-semibold text-slate-900">Vector PDF ESG Reports</h2>
            <p className="text-xs text-slate-600">
              Generate shareable multi-page PDF summaries with charts &amp; audit disclosures.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
            Signed in as {user.email}
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            {user.name}&apos;s Workspace
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Saved fleet audits, bookmarked comparisons, emissions trends, and PDF exports.
          </p>
        </div>
        <div className="flex gap-2">
          <Link href="/fleet" className="btn-primary">
            New Fleet Audit
          </Link>
          <Link href="/compare" className="btn-secondary">
            New Comparison
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading && (
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" /> Refreshing saved records...
        </div>
      )}

      {/* Trend Chart */}
      {trends.length > 0 && (
        <div className="card p-6 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Saved Fleet Emissions Trend (tCO₂ / year)
            </h2>
            <p className="text-xs text-slate-500">
              Chronological emissions across your saved fleet audit snapshots.
            </p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                <defs>
                  <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#0f766e" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#0f766e" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="title"
                  tick={{ fontSize: 11 }}
                  tickFormatter={(s: string) => (s.length > 16 ? `${s.slice(0, 15)}…` : s)}
                />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(v: number) => [`${Number(v).toFixed(2)} tCO₂/yr`, "Total Fleet"]}
                />
                <Area
                  type="monotone"
                  dataKey="total_annual_co2_tonnes"
                  stroke="#0f766e"
                  strokeWidth={2.5}
                  fill="url(#trendGrad)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Saved Audits */}
      <div className="card overflow-hidden">
        <div className="border-b border-line px-6 py-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-tealbrand" />
            Saved Fleet Audits ({audits.length})
          </h2>
        </div>
        {audits.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No saved fleet audits yet. Run an audit on{" "}
            <Link href="/fleet" className="font-semibold text-forest hover:underline">
              Fleet Audit
            </Link>{" "}
            and click Save Audit.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-xs">
              <thead className="bg-slate-50 text-left text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Audit</th>
                  <th className="px-4 py-3">Grid</th>
                  <th className="px-4 py-3 text-right">Vehicles</th>
                  <th className="px-4 py-3 text-right">Total tCO₂/yr</th>
                  <th className="px-4 py-3 text-right">Energy Bill</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line bg-white">
                {audits.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{a.title}</p>
                      <p className="text-[11px] text-slate-500">
                        {new Date(a.created_at).toLocaleString("en-IN")}
                      </p>
                    </td>
                    <td className="px-4 py-3 font-mono">{a.grid_gco2_per_kwh.toFixed(0)} g/kWh</td>
                    <td className="px-4 py-3 text-right font-mono">{a.total_vehicles}</td>
                    <td className="px-4 py-3 text-right font-mono font-semibold">
                      {a.total_annual_co2_tonnes.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">
                      {formatINR(a.total_annual_energy_cost_inr)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            void downloadAuthenticatedPdf(
                              `/api/saved/audits/${a.id}/pdf`,
                              `gatimetric_audit_${a.id}.pdf`
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-forest hover:bg-forest-soft transition"
                        >
                          <FileDown className="h-3.5 w-3.5" />
                          PDF
                        </button>
                        <button
                          type="button"
                          aria-label={`Delete ${a.title}`}
                          onClick={async () => {
                            await deleteSavedAudit(a.id);
                            void loadWorkspace();
                          }}
                          className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 transition"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Saved Comparisons */}
      <div className="card overflow-hidden">
        <div className="border-b border-line px-6 py-4">
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Scale className="h-4 w-4 text-forest" />
            Saved Buyer Comparisons ({comparisons.length})
          </h2>
        </div>
        {comparisons.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No saved comparisons yet. Bookmark one from the{" "}
            <Link href="/compare" className="font-semibold text-forest hover:underline">
              Buyer Advisor
            </Link>
            .
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-xs">
              <thead className="bg-slate-50 text-left text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Comparison</th>
                  <th className="px-4 py-3">Segment</th>
                  <th className="px-4 py-3">Baseline</th>
                  <th className="px-4 py-3 text-right">Grid</th>
                  <th className="px-4 py-3 text-right">Annual km</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line bg-white">
                {comparisons.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{c.title}</p>
                      <p className="text-[11px] text-slate-500">
                        {new Date(c.created_at).toLocaleString("en-IN")}
                      </p>
                    </td>
                    <td className="px-4 py-3">{c.segment}</td>
                    <td className="px-4 py-3 text-slate-600">{c.baseline_label}</td>
                    <td className="px-4 py-3 text-right font-mono">
                      {c.grid_gco2_per_kwh.toFixed(0)} g/kWh
                    </td>
                    <td className="px-4 py-3 text-right font-mono">
                      {c.annual_km.toLocaleString("en-IN")}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            void downloadAuthenticatedPdf(
                              `/api/saved/comparisons/${c.id}/pdf`,
                              `gatimetric_compare_${c.id}.pdf`
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-forest hover:bg-forest-soft transition"
                        >
                          <FileDown className="h-3.5 w-3.5" />
                          PDF
                        </button>
                        <button
                          type="button"
                          aria-label={`Delete ${c.title}`}
                          onClick={async () => {
                            await deleteSavedComparison(c.id);
                            void loadWorkspace();
                          }}
                          className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 transition"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
