"use client";

import { useState } from "react";
import { HelpCircle } from "lucide-react";

export function InfoTooltip({
  text,
  label = "Learn more",
  dark = false,
}: {
  text: string;
  label?: string;
  dark?: boolean;
}) {
  const [open, setOpen] = useState(false);

  return (
    <span
      className="relative inline-flex items-center align-middle"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={label}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((prev) => !prev);
        }}
        className={`inline-flex items-center justify-center rounded-full p-0.5 transition ${
          dark
            ? "text-emerald-200/70 hover:text-emerald-200"
            : "text-slate-400 hover:text-tealbrand"
        }`}
      >
        <HelpCircle className="h-3.5 w-3.5" />
      </button>
      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-xl border border-slate-700/60 bg-slate-900 px-3 py-2 text-[11px] font-normal normal-case tracking-normal leading-relaxed text-slate-100 shadow-xl pointer-events-none"
        >
          {text}
        </span>
      )}
    </span>
  );
}
