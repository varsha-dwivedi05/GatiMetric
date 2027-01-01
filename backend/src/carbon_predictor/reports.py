"""Pure-Python multi-page vector PDF report generator using matplotlib PdfPages.

Uses ASCII-safe units ('CO2', 'gCO2/kWh', 'INR') so standard PDF Helvetica renders
cleanly with zero missing-glyph boxes across Windows, Linux, and Docker containers.
"""

from __future__ import annotations

import io
import textwrap
from datetime import UTC, datetime
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

matplotlib.use("Agg")

DARK_BG = "#0B1914"
FOREST = "#0F5132"
TEAL = "#0F766E"
SLATE_900 = "#0F172A"
SLATE_600 = "#475569"
SLATE_400 = "#94A3B8"
BORDER = "#DCE4DF"
LIGHT_BG = "#F6F8F6"
AMBER = "#B45309"
RED = "#B91C1C"


def _ascii_safe(text: object) -> str:
    """Replace Unicode subscripts/currency glyphs unsupported by core PDF Type-1 Helvetica."""
    s = str(text)
    return (
        s.replace("₂", "2")
        .replace("₹", "INR ")
        .replace("–", "-")
        .replace("—", " - ")
        .replace("−", "-")
        .replace("≤", "<=")
        .replace("×", "x")
        .replace("·", "|")
    )


def _draw_header(fig: plt.Figure, title: str, subtitle: str, page_label: str) -> None:
    ax_hdr = fig.add_axes([0, 0.90, 1, 0.10])
    ax_hdr.set_xlim(0, 1)
    ax_hdr.set_ylim(0, 1)
    ax_hdr.axis("off")
    ax_hdr.add_patch(plt.Rectangle((0, 0), 1, 1, color=DARK_BG))
    ax_hdr.text(0.045, 0.62, "GATIMETRIC", color="#34D399", fontsize=9, fontweight="bold")
    ax_hdr.text(0.045, 0.25, _ascii_safe(title), color="white", fontsize=15, fontweight="bold")
    ax_hdr.text(0.955, 0.62, _ascii_safe(page_label), color="#94A3B8", fontsize=8, ha="right")
    ax_hdr.text(0.955, 0.25, _ascii_safe(subtitle), color="#CBD5E1", fontsize=8, ha="right")


def _draw_footer(fig: plt.Figure, disclaimer: str) -> None:
    fig.text(0.045, 0.025, _ascii_safe(disclaimer), fontsize=7, color=SLATE_600)
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    fig.text(0.955, 0.025, f"Generated {ts}", fontsize=7, color=SLATE_400, ha="right")


def _draw_kpi_cards(
    fig: plt.Figure, cards: list[tuple[str, str, str]], y_bottom: float = 0.77
) -> None:
    n = len(cards)
    gap = 0.02
    margin = 0.045
    width = (1.0 - 2 * margin - gap * (n - 1)) / n
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, (label, value, sub) in enumerate(cards):
        x = margin + i * (width + gap)
        box = FancyBboxPatch(
            (x, y_bottom),
            width,
            0.095,
            boxstyle="round,pad=0.008,rounding_size=0.01",
            facecolor=LIGHT_BG,
            edgecolor=BORDER,
            linewidth=0.8,
        )
        ax.add_patch(box)
        ax.text(x + 0.012, y_bottom + 0.072, _ascii_safe(label), fontsize=7.5, color=SLATE_600)
        ax.text(
            x + 0.012,
            y_bottom + 0.036,
            _ascii_safe(value),
            fontsize=13,
            fontweight="bold",
            color=SLATE_900,
        )
        ax.text(x + 0.012, y_bottom + 0.012, _ascii_safe(sub), fontsize=6.8, color=SLATE_600)


def generate_fleet_audit_pdf(title: str, audit_result: dict[str, Any]) -> bytes:
    """Render a multi-page vector ESG PDF report for a fleet audit."""
    buf = io.BytesIO()
    summary = audit_result.get("summary", {})
    brief = audit_result.get("decision_brief", {})
    drift = audit_result.get("drift_check", {})
    vehicles = audit_result.get("vehicles", [])
    skipped = audit_result.get("skipped_rows", [])

    with PdfPages(buf) as pdf:
        # ---- Page 1: Executive Summary + Priority Bar Chart ----
        fig = plt.figure(figsize=(8.27, 11.69))  # A4 Portrait
        grid_hdr = (
            f"Grid: {summary.get('grid_label', 'India National')} "
            f"({summary.get('grid_gco2_per_kwh', 675):.0f} gCO2/kWh)"
        )
        _draw_header(
            fig,
            f"Fleet ESG Carbon Audit: {title}",
            grid_hdr,
            "Page 1 of 2 | Executive Summary",
        )
        band_lo = summary.get("total_annual_co2_low_tonnes", 0)
        band_hi = summary.get("total_annual_co2_high_tonnes", 0)
        dq_sub = (
            f"{summary.get('missing_consumption_imputed_by_ml', 0)} ML-imp | "
            f"{summary.get('skipped_rows_count', 0)} skipped"
        )
        _draw_kpi_cards(
            fig,
            [
                (
                    "TOTAL ANNUAL CO2",
                    f"{summary.get('total_annual_co2_tonnes', 0):.1f} t",
                    f"Band {band_lo:.1f}-{band_hi:.1f} t/yr",
                ),
                (
                    "ENERGY SPEND",
                    f"INR {summary.get('total_annual_energy_cost_inr', 0):,.0f}",
                    f"{summary.get('total_vehicles', 0)} vehicles audited",
                ),
                (
                    "TOP-5 EV SWAP SAVE",
                    f"-{summary.get('top_5_switch_saving_t_yr', 0):.1f} t/yr",
                    f"Fleet net: {summary.get('total_ev_switch_saving_t_yr', 0):+.1f} t/yr",
                ),
                (
                    "DATA QUALITY",
                    f"{summary.get('anomalies_flagged', 0)} flags",
                    dq_sub,
                ),
            ],
            y_bottom=0.77,
        )

        # Decision Brief block
        fig.text(
            0.045,
            0.725,
            "DECISION BRIEF (RULE-BASED, GROUNDED IN AUDIT)",
            fontsize=8.5,
            fontweight="bold",
            color=FOREST,
        )
        y = 0.700
        if brief.get("headline"):
            for line in textwrap.wrap(_ascii_safe(brief["headline"]), width=98):
                fig.text(0.045, y, line, fontsize=9.2, fontweight="bold", color=SLATE_900)
                y -= 0.019
            y -= 0.006
        for b in brief.get("bullets", [])[:6]:
            for idx_l, line in enumerate(textwrap.wrap(_ascii_safe(b), width=98)):
                prefix = "- " if idx_l == 0 else "  "
                fig.text(0.045, y, prefix + line, fontsize=8.1, color=SLATE_600)
                y -= 0.017

        # Vector Chart: Top 10 EV Swap Potential
        top_chart = [v for v in vehicles if v.get("ev_switch_co2_saving_t_yr", 0) != 0][:10]
        if top_chart:
            ax_c = fig.add_axes([0.27, 0.25, 0.67, 0.26])
            names = [
                _ascii_safe(f"{v.get('vehicle_id', '')} {v.get('model', '')}"[:24])
                for v in top_chart
            ]
            vals = [float(v.get("ev_switch_co2_saving_t_yr", 0)) for v in top_chart]
            colors = [TEAL if val >= 0 else RED for val in vals]
            ax_c.barh(names, vals, color=colors, height=0.62)
            ax_c.invert_yaxis()
            ax_c.axvline(0, color=SLATE_400, linewidth=0.8)
            ax_c.set_xlabel(
                "Annual CO2 Reduction vs. Class-Matched EV (tCO2/yr)", fontsize=8, color=SLATE_600
            )
            ax_c.set_title(
                "Replacement Priority Ranking (Top 10 Candidates)",
                fontsize=10,
                fontweight="bold",
                color=SLATE_900,
                loc="left",
                pad=8,
            )
            ax_c.tick_params(axis="both", labelsize=7.5)
            ax_c.spines["top"].set_visible(False)
            ax_c.spines["right"].set_visible(False)
            ax_c.grid(axis="x", linestyle="--", alpha=0.3)

        # Domain Drift Summary box
        fig.text(
            0.045,
            0.19,
            "UPLOADED FLEET VS. TRAINING DOMAIN CHECK (SCIPY KS / PSI)",
            fontsize=8.5,
            fontweight="bold",
            color=FOREST,
        )
        drift_txt = (
            f"Status: {str(drift.get('overall_status', 'n/a')).replace('_', ' ').upper()} "
            f"(n={drift.get('n_4w_ice_rows_checked', 0)} 4W ICE rows checked). "
            f"{drift.get('summary', '')}"
        )
        y_d = 0.167
        for line in textwrap.wrap(_ascii_safe(drift_txt), width=102):
            fig.text(0.045, y_d, line, fontsize=8, color=SLATE_600)
            y_d -= 0.016

        # Caveat block
        fig.text(
            0.045,
            0.105,
            "METHODOLOGY & UPSTREAM ASYMMETRY DISCLOSURE",
            fontsize=8,
            fontweight="bold",
            color=AMBER,
        )
        caveat_txt = (
            f"WTW={'ON' if summary.get('include_wtt') else 'OFF'}, "
            f"AT&C/T&D Loss={'ON (~15%)' if summary.get('include_td_loss') else 'OFF'}, "
            f"Driving Profile={summary.get('driving_profile', '')}. " + str(brief.get("caveat", ""))
        )
        y_cv = 0.085
        for line in textwrap.wrap(_ascii_safe(caveat_txt), width=104):
            fig.text(0.045, y_cv, line, fontsize=7.5, color=SLATE_600)
            y_cv -= 0.015

        _draw_footer(
            fig,
            "GatiMetric ESG Decision-Support Report | "
            "Not a statutory BRSR / ISO 14064 assurance certificate.",
        )
        pdf.savefig(fig)
        plt.close(fig)

        # ---- Page 2: Audited Vehicle Register & Skipped Rows ----
        fig2 = plt.figure(figsize=(8.27, 11.69))
        _draw_header(
            fig2,
            "Audited Fleet Register & Data Quality Log",
            title,
            "Page 2 of 2 | Register",
        )
        ax_t = fig2.add_axes([0.04, 0.25, 0.92, 0.61])
        ax_t.axis("off")

        table_rows = []
        shown = vehicles[:26]
        for v in shown:
            rank = (
                f"#{v['replacement_priority_rank']}" if v.get("replacement_priority_rank") else "-"
            )
            flag = "ANOM" if v.get("anomaly_flag") else ("OOD" if v.get("ood_warning") else "OK")
            table_rows.append(
                [
                    rank,
                    _ascii_safe(str(v.get("vehicle_id", ""))[:10]),
                    _ascii_safe(f"{v.get('make', '')} {v.get('model', '')}"[:20]),
                    _ascii_safe(str(v.get("fuel_type", ""))[:10]),
                    _ascii_safe(str(v.get("estimation_mode", ""))[:11]),
                    f"{v.get('operating_co2_g_per_km', 0):.0f}",
                    f"{v.get('annual_co2_tonnes', 0):.2f}",
                    f"{v.get('ev_switch_co2_saving_t_yr', 0):+.2f}",
                    f"{v.get('ev_switch_cost_saving_inr_yr', 0):+,.0f}",
                    flag,
                ]
            )
        if not table_rows:
            table_rows = [["-", "-", "No rows", "-", "-", "-", "-", "-", "-", "-"]]

        col_labels = [
            "Rank",
            "ID",
            "Vehicle",
            "Fuel",
            "Mode",
            "g/km",
            "t/yr",
            "EV t/yr",
            "EV INR/yr",
            "Flag",
        ]
        tbl = ax_t.table(
            cellText=table_rows,
            colLabels=col_labels,
            loc="upper center",
            cellLoc="left",
            colWidths=[0.055, 0.085, 0.21, 0.095, 0.11, 0.07, 0.07, 0.085, 0.125, 0.065],
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.0)
        tbl.scale(1.0, 1.32)
        for (r_idx, _c_idx), cell in tbl.get_celld().items():
            cell.set_edgecolor(BORDER)
            cell.set_linewidth(0.5)
            if r_idx == 0:
                cell.set_facecolor(FOREST)
                cell.set_text_props(color="white", fontweight="bold")
            elif r_idx % 2 == 0:
                cell.set_facecolor(LIGHT_BG)

        if len(vehicles) > len(shown):
            fig2.text(
                0.045,
                0.23,
                f"Showing top {len(shown)} of {len(vehicles)} vehicles. "
                "Export CSV for full register.",
                fontsize=7.5,
                color=SLATE_600,
            )

        # Skipped rows log
        fig2.text(
            0.045,
            0.19,
            f"SKIPPED / INVALID ROWS ({len(skipped)})",
            fontsize=8.5,
            fontweight="bold",
            color=AMBER if skipped else FOREST,
        )
        if not skipped:
            fig2.text(
                0.045, 0.165, "No rows were skipped during validation.", fontsize=8, color=SLATE_600
            )
        else:
            y_s = 0.165
            for s in skipped[:8]:
                txt = _ascii_safe(
                    f"Row {s.get('row_number')} ({s.get('vehicle_id')}): {s.get('reason')}"
                )
                fig2.text(0.045, y_s, txt[:110], fontsize=7.3, color=SLATE_600)
                y_s -= 0.016

        _draw_footer(
            fig2,
            "GatiMetric | Sources: CEA v22.0 FY 2025-26, IPCC 2006 / India GHG Program (2015).",
        )
        pdf.savefig(fig2)
        plt.close(fig2)

    buf.seek(0)
    return buf.read()


def generate_comparison_pdf(title: str, comparison_result: dict[str, Any]) -> bytes:
    """Render a crisp single-page vector PDF summary for a saved Buyer Comparison."""
    buf = io.BytesIO()
    vehicles = comparison_result.get("vehicles", [])
    curves = comparison_result.get("yearly_curves", [])
    brief = comparison_result.get("decision_brief", {})
    horizon = int(comparison_result.get("horizon_years", 8))

    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))
        cmp_hdr = (
            f"Segment: {comparison_result.get('segment', '')} | "
            f"Grid: {comparison_result.get('grid_gco2_per_kwh', 675):.0f} gCO2/kWh"
        )
        _draw_header(
            fig,
            f"Vehicle Lifecycle Comparison: {title}",
            cmp_hdr,
            "Page 1 of 1 | Buyer Advisor",
        )
        _draw_kpi_cards(
            fig,
            [
                (
                    "ANNUAL DISTANCE",
                    f"{comparison_result.get('annual_km', 0):,.0f} km",
                    str(comparison_result.get("driving_profile", "")).replace("_", " "),
                ),
                (
                    "GRID INTENSITY",
                    f"{comparison_result.get('grid_gco2_per_kwh', 0):.0f} g/kWh",
                    f"T&D loss: {'ON' if comparison_result.get('include_td_loss') else 'OFF'}",
                ),
                (
                    "HORIZON",
                    f"{horizon} years",
                    f"Battery: {comparison_result.get('battery_mfg_kg_per_kwh', 75):.0f} kg/kWh",
                ),
                (
                    "BASELINE",
                    _ascii_safe(str(comparison_result.get("baseline_label", ""))[:18]),
                    f"WTW: {'ON' if comparison_result.get('include_wtt') else 'OFF'}",
                ),
            ],
            y_bottom=0.77,
        )

        # Decision brief
        fig.text(0.045, 0.725, "DECISION BRIEF", fontsize=8.5, fontweight="bold", color=FOREST)
        y = 0.700
        for line in textwrap.wrap(_ascii_safe(brief.get("headline", "")), width=98):
            fig.text(0.045, y, line, fontsize=9.2, fontweight="bold", color=SLATE_900)
            y -= 0.019
        for b in brief.get("bullets", [])[:4]:
            for idx_l, line in enumerate(textwrap.wrap(_ascii_safe(b), width=98)):
                fig.text(
                    0.045, y, ("- " if idx_l == 0 else "  ") + line, fontsize=8.0, color=SLATE_600
                )
                y -= 0.017

        # Cumulative CO2 curve chart
        if curves and vehicles:
            ax_l = fig.add_axes([0.09, 0.35, 0.85, 0.23])
            years = [pt["year"] for pt in curves]
            palette = ["#0F5132", "#0F766E", "#0284C7", "#B45309", "#DC2626", "#64748B", "#7C3AED"]
            for idx_v, v in enumerate(vehicles[:7]):
                key = f"{v['label']}__co2"
                ys = [pt.get(key, 0) for pt in curves]
                ax_l.plot(
                    years,
                    ys,
                    marker="o",
                    markersize=3,
                    linewidth=2,
                    color=palette[idx_v % len(palette)],
                    label=_ascii_safe(v["label"][:28]),
                )
            ax_l.set_xlabel("Ownership Year", fontsize=8, color=SLATE_600)
            ax_l.set_ylabel("Cumulative tCO2 (incl. battery debt)", fontsize=8, color=SLATE_600)
            ax_l.set_title(
                f"{horizon}-Year Cumulative Lifecycle CO2",
                fontsize=10,
                fontweight="bold",
                loc="left",
                pad=8,
            )
            ax_l.legend(fontsize=6.8, ncol=2, frameon=False)
            ax_l.grid(linestyle="--", alpha=0.3)
            ax_l.spines["top"].set_visible(False)
            ax_l.spines["right"].set_visible(False)

        # Comparison table
        ax_tbl = fig.add_axes([0.04, 0.11, 0.92, 0.19])
        ax_tbl.axis("off")
        rows_data = []
        for v in vehicles[:10]:
            payback = (
                "Baseline"
                if v.get("is_baseline")
                else (
                    "Immediate"
                    if v.get("cost_payback_years") == 0
                    else (
                        f"{v['cost_payback_years']} yrs"
                        if v.get("cost_payback_years") is not None
                        else "-"
                    )
                )
            )
            be_km = (
                "Baseline"
                if v.get("is_baseline")
                else (
                    f"{v['carbon_breakeven_km']:,.0f} km"
                    if v.get("carbon_breakeven_km") is not None
                    else "Never"
                )
            )
            rows_data.append(
                [
                    _ascii_safe(str(v.get("label", ""))[:28]),
                    _ascii_safe(v.get("fuel_type", "")),
                    f"{v.get('operating_co2_g_per_km', 0):.0f}",
                    f"{v.get('annual_co2_tonnes', 0):.2f}",
                    f"INR {v.get('annual_energy_cost_inr', 0):,.0f}",
                    be_km,
                    payback,
                ]
            )
        tbl = ax_tbl.table(
            cellText=rows_data,
            colLabels=[
                "Profile",
                "Fuel",
                "g/km",
                "tCO2/yr",
                "Energy/yr",
                "CO2 Breakeven",
                "Payback",
            ],
            loc="upper center",
            cellLoc="left",
            colWidths=[0.30, 0.11, 0.08, 0.09, 0.15, 0.15, 0.12],
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.2)
        tbl.scale(1.0, 1.35)
        for (r_idx, _c_idx), cell in tbl.get_celld().items():
            cell.set_edgecolor(BORDER)
            cell.set_linewidth(0.5)
            if r_idx == 0:
                cell.set_facecolor(FOREST)
                cell.set_text_props(color="white", fontweight="bold")
            elif r_idx % 2 == 0:
                cell.set_facecolor(LIGHT_BG)

        _draw_footer(
            fig,
            _ascii_safe(
                brief.get("caveat", "GatiMetric Buyer Comparison — Editable Reference Assumptions.")
            ),
        )
        pdf.savefig(fig)
        plt.close(fig)

    buf.seek(0)
    return buf.read()
