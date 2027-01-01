from pathlib import Path
import pandas as pd

SOURCE_FILE = Path("owid_energy.csv")
SOURCE_URL = "https://catalog.ourworldindata.org/energy/owid_energy/owid_energy.csv"
OUTPUT_FILE = Path("data/owid_energy_clean.csv")

SELECTED_COLS = [
    "country",
    "iso_code",
    "year",
    "population",
    "electricity_carbon_intensity_gco2eq_per_kwh",
    "electricity_emissions_mtco2eq",
    "renewables_electricity_share_pct",
    "renewables_electricity_twh",
    "coal_electricity_share_pct",
    "coal_electricity_twh",
    "fossil_fuels_electricity_share_pct",
    "fossil_fuels_electricity_twh",
    "electricity_demand_per_capita_kwh",
    "electricity_demand_twh",
    "electricity_generation_twh",
    "gas_electricity_share_pct",
    "oil_electricity_share_pct",
    "hydro_electricity_share_pct",
    "solar_electricity_share_pct",
    "wind_electricity_share_pct",
    "bioenergy_electricity_share_pct",
    "nuclear_electricity_share_pct",
]


def main() -> None:
    src = SOURCE_FILE if SOURCE_FILE.exists() else SOURCE_URL
    df = pd.read_csv(src, usecols=SELECTED_COLS)
    clean = df[
        df["iso_code"].notna()
        & (df["iso_code"].str.len() == 3)
        & (df["year"] >= 2000)
    ].copy()
    clean = clean.sort_values(["country", "year"]).reset_index(drop=True)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(OUTPUT_FILE, index=False)
    print(f"Tersimpan: {OUTPUT_FILE} ({len(clean):,} baris, {len(clean.columns)} kolom)")


if __name__ == "__main__":
    main()