"""Deterministic environmental calculations and unit conversions.

All environmental metrics in EcoNexus AI are computed deterministically in Python
so LLMs never invent or approximate operational math.
"""

LITRES_PER_US_GALLON = 3.785411784


def kw_to_kwh(power_kw: float, hours: float) -> float:
    """Convert average electrical/thermal power (kW) over duration (h) to energy (kWh)."""
    if power_kw < 0 or hours < 0:
        raise ValueError("power_kw and hours must be non-negative")
    return round(power_kw * hours, 4)


def kwh_to_kw(energy_kwh: float, hours: float) -> float:
    """Convert energy (kWh) over a reporting period (h) to average power (kW)."""
    if energy_kwh < 0 or hours <= 0:
        raise ValueError("energy_kwh must be non-negative and hours must be positive")
    return round(energy_kwh / hours, 4)


def gallons_to_litres(gallons: float) -> float:
    """Convert US gallons to litres."""
    if gallons < 0:
        raise ValueError("gallons must be non-negative")
    return round(gallons * LITRES_PER_US_GALLON, 4)


def litres_to_m3(litres: float) -> float:
    """Convert litres to cubic metres (m3)."""
    if litres < 0:
        raise ValueError("litres must be non-negative")
    return round(litres / 1000.0, 4)


def daily_to_annual(daily_value: float, days: int = 365) -> float:
    """Scale a 24-hour value to an annual total."""
    if days <= 0:
        raise ValueError("days must be positive")
    return round(daily_value * days, 4)


def kwh_day_to_mwh_year(kwh_per_day: float, days: int = 365) -> float:
    """Convert daily energy (kWh/day or kWh_th/day) to annual MWh/year (or MWh_th/year)."""
    if kwh_per_day < 0 or days <= 0:
        raise ValueError("kwh_per_day must be non-negative and days must be positive")
    return round((kwh_per_day * days) / 1000.0, 2)


def monthly_litres_to_daily(monthly_litres: float, days_per_month: float = 30.0) -> float:
    """Convert monthly water volume (litres/month) to litres/day using 30-day convention."""
    if monthly_litres < 0 or days_per_month <= 0:
        raise ValueError("monthly_litres must be non-negative and days_per_month positive")
    return round(monthly_litres / days_per_month, 4)


def kg_day_to_tonnes_year(kg_per_day: float, days: int = 365) -> float:
    """Convert kg CO2e/day to metric tonnes CO2e/year (1 metric tonne = 1000 kg)."""
    if days <= 0:
        raise ValueError("days must be positive")
    return round((kg_per_day * days) / 1000.0, 2)


def tonnes_year_to_kg_day(tonnes_per_year: float, days: int = 365) -> float:
    """Convert metric tonnes CO2e/year to kg CO2e/day (1 metric tonne = 1000 kg)."""
    if days <= 0:
        raise ValueError("days must be positive")
    return round((tonnes_per_year * 1000.0) / days, 2)


def calculate_pue(total_facility_kwh: float, it_load_kwh: float) -> float:
    """Power Usage Effectiveness (dimensionless = Total Facility Energy / IT Equipment Energy)."""
    if it_load_kwh <= 0:
        raise ValueError("it_load_kwh must be positive")
    if total_facility_kwh < it_load_kwh:
        raise ValueError("total_facility_kwh cannot be less than it_load_kwh")
    return round(total_facility_kwh / it_load_kwh, 3)


def calculate_wue(water_consumed_liters: float, it_load_kwh: float) -> float:
    """Water Usage Effectiveness (L/kWh = Site water consumed in litres / IT energy in kWh)."""
    if it_load_kwh <= 0:
        raise ValueError("it_load_kwh must be positive")
    if water_consumed_liters < 0:
        raise ValueError("water_consumed_liters cannot be negative")
    return round(water_consumed_liters / it_load_kwh, 3)


def calculate_cue(carbon_emissions_kg_co2e: float, it_load_kwh: float) -> float:
    """Carbon Usage Effectiveness (kg CO2e/kWh = Operational Scope 2 kg CO2e / IT energy in kWh)."""
    if it_load_kwh <= 0:
        raise ValueError("it_load_kwh must be positive")
    if carbon_emissions_kg_co2e < 0:
        raise ValueError("carbon_emissions_kg_co2e cannot be negative")
    return round(carbon_emissions_kg_co2e / it_load_kwh, 4)


def calculate_scope2_emissions_kg(
    total_facility_kwh: float,
    grid_carbon_intensity_gco2_kwh: float,
    renewable_share_pct: float = 0.0,
) -> float:
    """Market-based Scope 2 emissions in kg CO2e after subtracting renewable share."""
    if total_facility_kwh < 0 or grid_carbon_intensity_gco2_kwh < 0:
        raise ValueError("energy and carbon intensity must be non-negative")
    if not 0.0 <= renewable_share_pct <= 100.0:
        raise ValueError("renewable_share_pct must be between 0 and 100")

    grid_kwh = total_facility_kwh * (1.0 - (renewable_share_pct / 100.0))
    return round((grid_kwh * grid_carbon_intensity_gco2_kwh) / 1000.0, 2)


def calculate_heat_recovery_rate_pct(
    heat_recovered_kwh_th: float,
    it_load_kwh: float,
) -> float:
    """Percentage of IT thermal output captured for reuse."""
    if it_load_kwh <= 0:
        raise ValueError("it_load_kwh must be positive")
    if heat_recovered_kwh_th < 0:
        raise ValueError("heat_recovered_kwh_th cannot be negative")
    rate = min((heat_recovered_kwh_th / it_load_kwh) * 100.0, 100.0)
    return round(rate, 2)
