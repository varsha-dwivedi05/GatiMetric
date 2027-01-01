"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogOut, User } from "lucide-react";
import { useApp } from "./AuthContext";
import { GatiMetricLogo } from "./GatiMetricLogo";

const NAV_ITEMS = [
  { href: "/", label: "Overview" },
  { href: "/estimate", label: "Estimator" },
  { href: "/compare", label: "Advisor" },
  { href: "/fleet", label: "Fleet Audit" },
  { href: "/history", label: "Workspace" },
  { href: "/model-card", label: "Model Card" },
];

export function Navbar() {
  const pathname = usePathname();
  const { apiState, user, openAuthModal, logout } = useApp();
  const isHome = pathname === "/";

  return (
    <header
      className={`sticky top-0 z-40 border-b backdrop-blur-md transition-colors ${
        isHome
          ? "border-white/10 bg-[#091510]/85 text-slate-100"
          : "border-line bg-white/90 text-slate-900"
      }`}
    >
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-6 sm:px-8 lg:px-10">
        <Link href="/" className="flex items-center gap-2.5 shrink-0 group">
          <GatiMetricLogo className="h-8 w-8 transition group-hover:scale-105" />
          <div className="leading-tight">
            <span
              className={`block text-sm font-semibold tracking-tight ${
                isHome ? "text-white" : "text-slate-900"
              }`}
            >
              GatiMetric
            </span>
            <span
              className={`block text-[10px] font-medium uppercase tracking-wider ${
                isHome ? "text-emerald-300/75" : "text-slate-500"
              }`}
            >
              India Carbon Intelligence
            </span>
          </div>
        </Link>

        <nav className="hidden lg:flex items-center gap-1">
          {NAV_ITEMS.map((item) => {
            const active =
              item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  isHome
                    ? active
                      ? "bg-emerald-500/20 text-emerald-200"
                      : "text-slate-300 hover:bg-white/10 hover:text-white"
                    : active
                    ? "bg-forest-soft text-forest"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2 shrink-0">
          <div
            title={
              apiState === "ready"
                ? "FastAPI backend connected and model ready"
                : apiState === "offline"
                ? "Backend unreachable — retrying automatically every 20s"
                : "Checking API status"
            }
            className={`hidden sm:flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
              isHome
                ? "border-white/15 bg-white/5 text-slate-200"
                : "border-slate-200 bg-slate-50 text-slate-600"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                apiState === "ready"
                  ? "bg-emerald-400"
                  : apiState === "offline"
                  ? "bg-amber-400"
                  : "bg-slate-400 animate-pulse"
              }`}
            />
            <span>
              {apiState === "ready"
                ? "API Ready"
                : apiState === "offline"
                ? "Offline"
                : "Connecting"}
            </span>
          </div>

          {user ? (
            <div className="flex items-center gap-1.5">
              <Link
                href="/history"
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                  isHome
                    ? "border-emerald-400/30 bg-emerald-500/15 text-emerald-100 hover:bg-emerald-500/25"
                    : "border-emerald-200 bg-forest-soft text-forest hover:bg-emerald-100/70"
                }`}
              >
                <User className="h-3.5 w-3.5" />
                <span className="max-w-[100px] truncate">{user.name.split(" ")[0]}</span>
              </Link>
              <button
                type="button"
                onClick={() => void logout()}
                title="Sign out"
                aria-label="Sign out"
                className={`rounded-lg p-1.5 transition ${
                  isHome
                    ? "text-slate-300 hover:bg-white/10 hover:text-white"
                    : "text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => openAuthModal("login")}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                isHome
                  ? "bg-emerald-500 text-slate-950 hover:bg-emerald-400"
                  : "bg-forest text-white hover:bg-forest-dark"
              }`}
            >
              Sign In
            </button>
          )}
        </div>
      </div>

      {/* Compact mobile / tablet navigation */}
      <nav
        className={`grid grid-cols-6 gap-0.5 sm:flex sm:items-center sm:gap-1 lg:hidden border-t px-2 sm:px-4 py-1.5 sm:py-2 ${
          isHome ? "border-white/10" : "border-line"
        }`}
      >
        {NAV_ITEMS.map((item) => {
          const active =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          const mobileLabel =
            item.href === "/model-card"
              ? "Model"
              : item.href === "/fleet"
              ? "Fleet"
              : item.href === "/history"
              ? "Saved"
              : item.label;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`whitespace-nowrap text-center rounded-md px-1 sm:px-2.5 py-1.5 sm:py-1 text-[10px] sm:text-xs font-medium ${
                isHome
                  ? active
                    ? "bg-emerald-500/20 text-emerald-200"
                    : "text-slate-300"
                  : active
                  ? "bg-forest-soft text-forest"
                  : "text-slate-600"
              }`}
            >
              <span className="sm:hidden">{mobileLabel}</span>
              <span className="hidden sm:inline">{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </header>
  );
}
