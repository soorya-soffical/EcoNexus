"""Consultancy-grade multi-page PDF report generator for EcoNexus AI."""

import re
from typing import Any

from fpdf import FPDF, XPos, YPos


def _ascii_safe(text: str) -> str:
    """Normalize Unicode punctuation/subscripts for Helvetica Latin-1 PDF output."""
    replacements = {
        "\u2192": "->",
        "\u2014": "-",
        "\u2013": "-",
        "\u2022": "-",
        "\u2082": "2",
        "\u00b3": "3",
        "\u00b0": " deg ",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _strip_markdown(text: str) -> str:
    """Remove raw Markdown syntax (**bold**, ### headings, backticks) for clean PDF prose."""
    cleaned = re.sub(r"\*\*", "", text or "")
    cleaned = re.sub(r"__", "", cleaned)
    cleaned = re.sub(r"`", "", cleaned)
    cleaned = re.sub(r"^#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
    return _ascii_safe(cleaned.strip())


class EcoNexusPDF(FPDF):
    """Branded PDF document with consistent header, footer, and page numbering."""

    def __init__(self, run_id: str) -> None:
        super().__init__()
        self.run_id = run_id
        self.set_auto_page_break(auto=True, margin=18)

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(23, 75, 105)  # Deep Ocean #174B69
        self.cell(
            0,
            6,
            _ascii_safe(f"EcoNexus AI | Data Center Sustainability Report ({self.run_id[:8]})"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        self.set_draw_color(169, 220, 207)  # Seafoam #A9DCCF
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)
        self.set_text_color(23, 55, 70)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(113, 132, 140)  # Secondary text #71848C
        self.cell(
            0,
            8,
            _ascii_safe(
                f"EcoNexus AI Environmental Intelligence | Operational telemetry: SIMULATED | Page {self.page_no()}/{{nb}}"
            ),
            align="C",
        )


def generate_analysis_pdf_bytes(run_data: dict[str, Any]) -> bytes:
    """Render a multi-page consultancy sustainability report from saved run data."""
    run_id = str(run_data.get("run_id") or "unknown")
    pdf = EcoNexusPDF(run_id=run_id)
    pdf.alias_nb_pages()
    w = pdf.epw

    def section_title(title: str) -> None:
        pdf.set_fill_color(221, 241, 233)  # Soft Mint #DDF1E9
        pdf.set_text_color(23, 75, 105)  # Deep Ocean #174B69
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(w, 8, f"  {_ascii_safe(title)}", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)
        pdf.set_text_color(23, 55, 70)

    def subheading(text: str) -> None:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(49, 142, 187)  # Ocean Blue #318EBB
        pdf.cell(w, 6, _ascii_safe(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(23, 55, 70)

    def body(text: str, size: int = 9.5) -> None:
        pdf.set_font("Helvetica", "", size)
        pdf.multi_cell(w, 5, _strip_markdown(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def table_row(col1: str, col2: str, col3: str, header: bool = False) -> None:
        if header:
            pdf.set_fill_color(23, 75, 105)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 9)
        else:
            pdf.set_fill_color(247, 250, 250)
            pdf.set_text_color(23, 55, 70)
            pdf.set_font("Helvetica", "", 9)
        c1 = w * 0.42
        c2 = w * 0.29
        c3 = w * 0.29
        pdf.cell(c1, 6.5, _ascii_safe(col1)[:45], border=1, fill=True)
        pdf.cell(c2, 6.5, _ascii_safe(col2)[:30], border=1, fill=True)
        pdf.cell(c3, 6.5, _ascii_safe(col3)[:30], border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(23, 55, 70)

    # --- PAGE 1: COVER & EXECUTIVE SUMMARY ---
    pdf.add_page()
    pdf.set_fill_color(23, 75, 105)
    pdf.rect(0, 0, pdf.w, 42, style="F")
    pdf.set_xy(pdf.l_margin, 12)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(w, 10, "EcoNexus AI", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(169, 220, 207)
    pdf.cell(w, 6, "Environmental Intelligence Sustainability Assessment", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(50)
    pdf.set_text_color(23, 55, 70)
    body(f"Analysis ID: {run_id}")
    body(f"Assessment Date: {run_data.get('created_at', 'N/A')}")
    body(f"Status: {run_data.get('status', 'completed')} | Data Origin: SIMULATED Operational Telemetry")
    pdf.ln(3)

    section_title("1. Assessment Scope & Executive Summary")
    subheading("Analyst Prompt & Objective")
    body(f"Prompt: {run_data.get('prompt', '')}")
    if run_data.get("intent"):
        body(f"Objective: {run_data.get('intent', '')}")
    pdf.ln(2)

    subheading("Master Agent Synthesis")
    raw_answer = str(run_data.get("final_answer") or "No final synthesis recorded.")
    main_narrative = raw_answer.split("---")[0]
    body(main_narrative)

    # --- PAGE 2: BASELINE METRICS & RIPPLEMIND PROJECTED IMPACT ---
    rm = run_data.get("ripplemind_projection") or {}
    first = rm.get("first_order_direct") or {}
    second = rm.get("second_order_cascade") or {}
    third = rm.get("third_order_community_annualized") or {}

    if first:
        pdf.add_page()
        section_title("2. Baseline vs. RippleMind Projected Outcomes (Deterministic Python)")
        body("Configured Sustainability Target: None configured (showing Baseline vs. Deterministic Projection).")
        pdf.ln(2)
        table_row("Metric (Standard Unit)", "Baseline", "Projected", header=True)
        table_row(
            "Electrical Power (kW)",
            f"{first.get('baseline_power_kw', 'N/A')} kW",
            f"{first.get('projected_power_kw', 'N/A')} kW",
        )
        table_row(
            "Electrical Energy (kWh/day)",
            f"{first.get('baseline_electricity_kwh_24h', 'N/A')} kWh/day",
            f"{first.get('projected_electricity_kwh_24h', 'N/A')} kWh/day",
        )
        table_row(
            "Annual Electrical Energy (MWh/year)",
            f"{third.get('baseline_annual_electricity_mwh', 'N/A')} MWh/yr",
            f"{third.get('projected_annual_electricity_mwh', 'N/A')} MWh/yr",
        )
        table_row(
            "Power Usage Effectiveness (dimensionless)",
            f"{first.get('baseline_pue', 'N/A')}",
            f"{first.get('projected_pue', 'N/A')}",
        )
        table_row(
            "Site Water Consumption (litres/day)",
            f"{first.get('baseline_water_liters_24h', 'N/A')} L/day",
            f"{first.get('projected_water_liters_24h', 'N/A')} L/day",
        )
        table_row(
            "Annual Water Consumption (m3/year)",
            f"{third.get('baseline_annual_water_m3', 'N/A')} m3/yr",
            f"{third.get('projected_annual_water_m3', 'N/A')} m3/yr",
        )
        table_row(
            "Water Usage Effectiveness (L/kWh)",
            f"{first.get('baseline_wue_l_per_kwh', 'N/A')} L/kWh",
            f"{first.get('projected_wue_l_per_kwh', 'N/A')} L/kWh",
        )
        table_row(
            "Scope 2 Emissions (kg CO2e/day)",
            f"{first.get('baseline_scope2_kgco2_24h', 'N/A')} kg/day",
            f"{first.get('projected_scope2_kgco2_24h', 'N/A')} kg/day",
        )
        table_row(
            "Annual Scope 2 (tonnes CO2e/year)",
            f"{third.get('baseline_annual_carbon_tonnes', 'N/A')} t/yr",
            f"{third.get('projected_annual_carbon_tonnes', 'N/A')} t/yr",
        )
        table_row(
            "Carbon Usage Effectiveness (kg CO2e/kWh)",
            f"{first.get('baseline_cue_kg_co2e_per_kwh', 'N/A')}",
            f"{first.get('projected_cue_kg_co2e_per_kwh', 'N/A')}",
        )
        table_row(
            "Renewable Energy Share (%)",
            f"{first.get('baseline_renewable_share_pct', 'N/A')}%",
            f"{first.get('projected_renewable_share_pct', 'N/A')}%",
        )
        pdf.ln(4)

        # Proportional Savings Bar Visual
        subheading("Projected Daily Savings Proportions")
        bars = [
            ("Energy Saved (kWh/day)", float(first.get("energy_saved_pct") or 0), f"{first.get('energy_saved_kwh_24h')} kWh/day ({first.get('energy_saved_pct')}%)"),
            ("Water Saved (litres/day)", float(first.get("water_saved_pct") or 0), f"{first.get('water_saved_liters_24h')} litres/day ({first.get('water_saved_pct')}%)"),
            ("Carbon Avoided (kg CO2e/day)", float(first.get("scope2_saved_pct") or 0), f"{first.get('scope2_saved_kgco2_24h')} kg CO2e/day ({first.get('scope2_saved_pct')}%)"),
        ]
        bar_w = w * 0.55
        for label, pct, val_label in bars:
            y = pdf.get_y()
            pdf.set_font("Helvetica", "", 8.5)
            pdf.cell(w * 0.42, 6, _ascii_safe(label))
            pdf.set_fill_color(220, 232, 236)
            pdf.rect(pdf.l_margin + w * 0.42, y + 1, bar_w, 4, style="F")
            fill_w = max(min((pct / 100.0) * bar_w, bar_w), 1.5)
            pdf.set_fill_color(35, 155, 117)  # Success Green #239B75
            pdf.rect(pdf.l_margin + w * 0.42, y + 1, fill_w, 4, style="F")
            pdf.set_x(pdf.l_margin + w * 0.42)
            pdf.cell(bar_w, 6, "", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(113, 132, 140)
            pdf.cell(w, 4.5, f"   Result: {_ascii_safe(val_label)}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_text_color(23, 55, 70)

        pdf.ln(3)
        if second:
            subheading("Thermal Cascade & Standardized Units")
            body(
                f"Waste Heat: Generated {second.get('projected_heat_generated_kwth')} kWth ({second.get('projected_heat_generated_kwh_th')} kWh_th/day) | "
                f"Technically Recoverable {second.get('technically_recoverable_heat_kwth')} kWth ({second.get('technically_recoverable_heat_kwh_th')} kWh_th/day) | "
                f"Projected Recovered {second.get('projected_heat_recovered_kwth')} kWth ({second.get('projected_heat_actually_recovered_kwh_th')} kWh_th/day, "
                f"{third.get('annual_useful_recovered_heat_mwh_th')} MWh_th/year) | "
                f"Recovery Pump Load {second.get('recovery_system_energy_consumed_kwh')} kWh/day."
            )
        if third:
            body(
                f"Annualized Savings (365-day scaling): {third.get('annual_energy_saved_kwh')} kWh/year ({third.get('annual_energy_saved_mwh')} MWh/year) electricity, "
                f"{third.get('annual_water_saved_m3')} m3/year water, "
                f"{third.get('annual_carbon_saved_tonnes')} metric tonnes CO2e/year avoided."
            )
        subheading("Standardized Unit Conversions & Calculation Methodology")
        body(
            f"Reporting Window: {rm.get('reporting_period', '24h')} | Power = kWh/day / 24 | Annual Energy (MWh/year) = kWh/day * 365 / 1000 | "
            "Water: 1 US gal = 3.785411784 L; m3/year = litres/day * 365 / 1000 | Carbon: 1 metric tonne = 1000 kg; "
            "PUE = Total kWh / IT kWh (dimensionless); WUE = Site Litres / IT kWh (L/kWh); CUE = Scope 2 kg CO2e / IT kWh (kg CO2e/kWh)."
        )
        if first.get("carbon_calculation_audit"):
            body(f"Carbon Boundary Audit: {first.get('carbon_calculation_audit')}", size=8.5)

    # --- PAGE 3: SPECIALIST AGENT FINDINGS & NEGOTIATION ---
    shared_mem = run_data.get("shared_memory") or {}
    agent_records = shared_mem.get("agent_records") or {}
    neg = run_data.get("negotiation_summary") or {}

    if agent_records or neg.get("conflicts"):
        pdf.add_page()
        if agent_records:
            section_title("3. Specialist Agent Findings")
            for domain, rec in agent_records.items():
                subheading(f"{domain.title()} Specialist")
                body(str(rec.get("findings") or ""))
                recs = rec.get("recommendations") or []
                if recs:
                    body("Recommended Actions: " + "; ".join(str(r) for r in recs), size=9)
                pdf.ln(1.5)

        conflicts = neg.get("conflicts") or []
        if conflicts:
            section_title("4. Negotiation & Trade-Off Decisions")
            for conf in conflicts:
                subheading(f"{conf.get('conflict_id')}: {conf.get('title')}")
                body(f"Selected Decision: {conf.get('selected_decision')}", size=9)
                body(f"Rationale: {conf.get('reason_for_selection')}", size=9)
                pdf.ln(1.5)

    # --- PAGE 4: GROUPED RAG EVIDENCE & LIMITATIONS ---
    citations = run_data.get("citations") or []
    pdf.add_page()
    section_title("5. Retrieved RAG Source Citations")
    if citations:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for c in citations:
            dname = str(c.get("doc_name") or "Unknown PDF")
            grouped.setdefault(dname, []).append(c)
        for dname, items in grouped.items():
            subheading(dname)
            for idx, item in enumerate(items, start=1):
                excerpt = str(item.get("text") or "").strip()
                excerpt_short = (excerpt[:220] + "...") if len(excerpt) > 220 else excerpt
                body(
                    f"Passage {idx} - Page {item.get('page_number')} (Relevance {round(float(item.get('score', 0)) * 100, 1)}%): {excerpt_short}",
                    size=8.5,
                )
            pdf.ln(1.5)
    else:
        body("No sustainability PDF passages were retrieved for this run.")

    section_title("6. Data Limitations & Consistency Status")
    consistency = run_data.get("consistency_report") or {}
    if consistency:
        body(f"Validation Status: {consistency.get('status', 'N/A')}")
        for issue in consistency.get("flagged_issues") or []:
            body(f"- Note: {issue}", size=9)
    body("- Operational facility telemetry is simulated for demonstration.")
    body("- Community district heating demand and utility tariff rates are not present in SQLite.")

    return bytes(pdf.output())
