from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# -----------------------------------------------------------------------------
# Konfigurasi halaman & penyesuaian ruang atas agar muat 1 layar tanpa scroll
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Pantau Dekarbonisasi Listrik — ASEAN & Global",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.6rem;
        padding-bottom: 1.2rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Konstanta kawasan, indikator, dan palet warna
# -----------------------------------------------------------------------------
ASEAN_ISO = ["IDN", "MYS", "SGP", "THA", "VNM", "PHL", "MMR", "KHM", "LAO", "BRN"]
APAC_ISO = ASEAN_ISO + ["CHN", "IND", "JPN", "KOR", "AUS", "NZL"]
G20_ISO = [
    "ARG", "AUS", "BRA", "CAN", "CHN", "FRA", "DEU", "IND", "IDN", "ITA",
    "JPN", "MEX", "RUS", "SAU", "ZAF", "KOR", "TUR", "GBR", "USA",
]

REGIONS = {
    "ASEAN (10 negara)": ASEAN_ISO,
    "ASEAN + Mitra Asia-Pasifik (16 negara)": APAC_ISO,
    "G20 (19 negara)": G20_ISO,
    "Seluruh Dunia (Top 25 di P1)": None,
}

INDICATORS = {
    "Emisi Kelistrikan": {
        "norm_col": "electricity_carbon_intensity_gco2eq_per_kwh",
        "norm_label": "Intensitas Karbon Listrik (gCO₂eq/kWh)",
        "norm_unit": "gCO₂eq/kWh",
        "raw_col": "electricity_emissions_mtco2eq",
        "raw_label": "Total Emisi Listrik (MtCO₂eq)",
        "raw_unit": "MtCO₂eq",
        "higher_is_worse": True,
        "norm_reason": (
            "Total emisi (MtCO₂eq) sangat dipengaruhi ukuran penduduk dan ekonomi; "
            "intensitas karbon per kWh mengukur seberapa kotor setiap unit listrik yang dibangkitkan."
        ),
    },
    "Energi Terbarukan (EBT)": {
        "norm_col": "renewables_electricity_share_pct",
        "norm_label": "Pangsa Listrik EBT (%)",
        "norm_unit": "%",
        "raw_col": "renewables_electricity_twh",
        "raw_label": "Pembangkitan Listrik EBT (TWh)",
        "raw_unit": "TWh",
        "higher_is_worse": False,
        "norm_reason": (
            "Volume TWh selalu dimenangkan negara besar; pangsa (%) menunjukkan proporsi "
            "kemajuan transisi energi yang setara antarnegara."
        ),
    },
    "Listrik Batu Bara": {
        "norm_col": "coal_electricity_share_pct",
        "norm_label": "Pangsa Listrik Batu Bara (%)",
        "norm_unit": "%",
        "raw_col": "coal_electricity_twh",
        "raw_label": "Pembangkitan Listrik Batu Bara (TWh)",
        "raw_unit": "TWh",
        "higher_is_worse": True,
        "norm_reason": (
            "Pangsa (%) menunjukkan tingkat ketergantungan bauran listrik pada batu bara "
            "tanpa bias ukuran sistem kelistrikan."
        ),
    },
    "Kebutuhan Listrik": {
        "norm_col": "electricity_demand_per_capita_kwh",
        "norm_label": "Kebutuhan Listrik per Kapita (kWh/orang)",
        "norm_unit": "kWh/orang",
        "raw_col": "electricity_demand_twh",
        "raw_label": "Total Kebutuhan Listrik (TWh)",
        "raw_unit": "TWh",
        "higher_is_worse": False,
        "norm_reason": (
            "Kebutuhan per kapita (kWh/orang) memisahkan tingkat elektrifikasi masyarakat "
            "dari sekadar besarnya jumlah penduduk."
        ),
    },
}

SCATTER_X_OPTIONS = {
    "Pangsa Listrik EBT (%)": (
        "renewables_electricity_share_pct",
        "Pangsa Listrik EBT (%)",
    ),
    "Kebutuhan Listrik per Kapita (kWh)": (
        "electricity_demand_per_capita_kwh",
        "Kebutuhan Listrik per Kapita (kWh/orang)",
    ),
    "Pangsa Listrik Batu Bara (%)": (
        "coal_electricity_share_pct",
        "Pangsa Listrik Batu Bara (%)",
    ),
}

COLOR_SELECTED = "#D9480F"
COLOR_ASEAN = "#2563EB"
COLOR_ALERT = "#DC2626"
PLOT_CONFIG = {"displayModeBar": False}


# -----------------------------------------------------------------------------
# Pemuatan data dengan caching (< 5 detik pada pemuatan kedua)
# -----------------------------------------------------------------------------
@st.cache_data(show_spinner="Memuat dataset energi OWID...")
def load_data() -> pd.DataFrame:
    clean_path = Path("data/owid_energy_clean.csv")
    raw_path = Path("owid_energy.csv")

    if clean_path.exists():
        df = pd.read_csv(clean_path)
    elif raw_path.exists():
        df = pd.read_csv(raw_path)
        df = df[
            df["iso_code"].notna()
            & (df["iso_code"].str.len() == 3)
            & (df["year"] >= 2000)
        ].copy()
    else:
        url = "https://catalog.ourworldindata.org/energy/owid_energy/owid_energy.csv"
        df = pd.read_csv(url)
        df = df[
            df["iso_code"].notna()
            & (df["iso_code"].str.len() == 3)
            & (df["year"] >= 2000)
        ].copy()

    df["year"] = df["year"].astype(int)
    df["is_asean"] = df["iso_code"].isin(ASEAN_ISO)
    return df


def fmt_num(val: float, decimals: int = 2) -> str:
    if pd.isna(val):
        return "— (data hilang)"
    return f"{val:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


df = load_data()

# -----------------------------------------------------------------------------
# Session state untuk interaksi terkoordinasi dari P1 ke P2, P3, dan P4
# -----------------------------------------------------------------------------
if "selected_country" not in st.session_state:
    st.session_state["selected_country"] = "Indonesia"
if "last_p1_click" not in st.session_state:
    st.session_state["last_p1_click"] = None
if "p1_key_ver" not in st.session_state:
    st.session_state["p1_key_ver"] = 0

# -----------------------------------------------------------------------------
# Sidebar — Kendali Utama
# -----------------------------------------------------------------------------
with st.sidebar:
    st.header("Pengaturan Analisis")

    region_name = st.selectbox(
        "Cakupan kawasan (P1 & P2)",
        options=list(REGIONS.keys()),
        index=0,
        help="Keadaan awal ASEAN sesuai fokus benchmarking regional analis EBTKE.",
    )

    selected_year = st.slider(
        "Tahun acuan (P1 & P4)",
        min_value=2000,
        max_value=2025,
        value=2024,
        help="Bawaan 2024: tahun terbaru dengan kelengkapan ASEAN 10/10 negara (2025 baru 6/10).",
    )

    indicator_name = st.selectbox(
        "Indikator utama (P1 & P2)",
        options=list(INDICATORS.keys()),
        index=0,
    )

    unit_mode = st.radio(
        "Satuan indikator",
        options=["Ternormalisasi (Bawaan)", "Jumlah Mentah"],
        index=0,
        help="Peringkat jumlah mentah mencerminkan ukuran negara, bukan tingkat kebersihan/transisi listrik.",
    )

    year_range = st.slider(
        "Rentang tahun tren & rincian (P2 & P3)",
        min_value=2000,
        max_value=2025,
        value=(2015, 2024),
        help="Bawaan 2015–2024 (10 tahun penuh) agar evaluasi tren tidak terpotong data parsial 2025.",
    )

    st.divider()
    ind_meta = INDICATORS[indicator_name]
    is_normalized = unit_mode.startswith("Ternormalisasi")
    active_col = ind_meta["norm_col"] if is_normalized else ind_meta["raw_col"]
    active_label = ind_meta["norm_label"] if is_normalized else ind_meta["raw_label"]
    active_unit = ind_meta["norm_unit"] if is_normalized else ind_meta["raw_unit"]

    st.caption(f"**Mengapa ternormalisasi jadi bawaan?** {ind_meta['norm_reason']}")
    st.caption(
        "**Penanganan data hilang:** Sel kosong tidak pernah diganti 0. "
        "Garis tren diputus pada tahun kosong dan negara tanpa data dicatat terpisah."
    )

# -----------------------------------------------------------------------------
# Persiapan data kawasan & pembacaan event klik terkoordinasi dari P1
# -----------------------------------------------------------------------------
region_isos = REGIONS[region_name]
if region_isos is not None:
    df_region = df[df["iso_code"].isin(region_isos)].copy()
    expected_countries = sorted(df[df["iso_code"].isin(region_isos)]["country"].unique().tolist())
else:
    df_region = df.copy()
    expected_countries = sorted(df["country"].unique().tolist())

df_p1_year = df_region[df_region["year"] == selected_year].copy()
present_valid = df_p1_year[df_p1_year[active_col].notna()].copy()
missing_countries = [c for c in expected_countries if c not in set(present_valid["country"])]

if region_isos is None:
    top25 = present_valid.sort_values(active_col, ascending=False).head(25)
    if (
        st.session_state["selected_country"] in set(present_valid["country"])
        and st.session_state["selected_country"] not in set(top25["country"])
    ):
        extra = present_valid[present_valid["country"] == st.session_state["selected_country"]]
        df_p1_plot = pd.concat([top25, extra], ignore_index=True)
    else:
        df_p1_plot = top25.copy()
else:
    df_p1_plot = present_valid.copy()

df_p1_plot = df_p1_plot.sort_values(active_col, ascending=True).reset_index(drop=True)
valid_p1_countries = set(df_p1_plot["country"])

# Sinkronkan klik dari P1 sebelum merender header dan seluruh tab
p1_widget_key = f"p1_chart_{st.session_state['p1_key_ver']}"
p1_prev_state = st.session_state.get(p1_widget_key)
if p1_prev_state and "selection" in p1_prev_state:
    pts = p1_prev_state["selection"].get("points", [])
    if pts:
        clicked_country = pts[0].get("y")
        if clicked_country in valid_p1_countries and clicked_country != st.session_state["last_p1_click"]:
            st.session_state["selected_country"] = clicked_country
            st.session_state["last_p1_click"] = clicked_country
            st.toast(f"Fokus berpindah ke {clicked_country} — P2, P3, dan P4 ikut diperbarui.")

if st.session_state["selected_country"] not in expected_countries:
    st.session_state["selected_country"] = "Indonesia" if "Indonesia" in expected_countries else expected_countries[0]

selected_country = st.session_state["selected_country"]

# -----------------------------------------------------------------------------
# Header & Strip Ringkasan Berpembanding (selalu tampil di atas seluruh tab)
# -----------------------------------------------------------------------------
st.markdown("### Pantau Dekarbonisasi Kelistrikan — ASEAN & Global")
st.caption(
    "Aplikasi eksplorasi bagi Analis Perencanaan Transisi Energi (Ditjen EBTKE) · "
    "Sumber: Our World in Data — Energy Dataset (Ember & Energy Institute, 2000–2025)"
)

median_region = present_valid[active_col].median() if not present_valid.empty else np.nan
others_valid = present_valid[present_valid["country"] != selected_country]
median_others = others_valid[active_col].median() if not others_valid.empty else np.nan

sel_row = present_valid[present_valid["country"] == selected_country]
sel_val = sel_row[active_col].iloc[0] if not sel_row.empty else np.nan

top_row = present_valid.sort_values(active_col, ascending=False).head(1)
top_country = top_row["country"].iloc[0] if not top_row.empty else "—"
top_val = top_row[active_col].iloc[0] if not top_row.empty else np.nan

m1, m2, m3 = st.columns(3)
with m1:
    with st.container(border=True):
        diff_top = top_val - median_region if pd.notna(top_val) and pd.notna(median_region) else np.nan
        tanda_top = "+" if pd.notna(diff_top) and diff_top >= 0 else ""
        st.caption(f"Tertinggi di {region_name.split(' (')[0]} ({selected_year}) — **{top_country}**")
        st.markdown(f"**{fmt_num(top_val)} {active_unit}**")
        st.caption(f"{tanda_top}{fmt_num(diff_top)} {active_unit} dari median kawasan ({fmt_num(median_region)})")

with m2:
    with st.container(border=True):
        diff_sel = sel_val - median_others if pd.notna(sel_val) and pd.notna(median_others) else np.nan
        st.caption(f"Fokus Aktif (dari klik P1): **{selected_country}** ({selected_year})")
        if pd.notna(sel_val):
            tanda_sel = "+" if diff_sel >= 0 else ""
            st.markdown(f"**{fmt_num(sel_val)} {active_unit}**")
            st.caption(f"{tanda_sel}{fmt_num(diff_sel)} {active_unit} dari median negara lain ({fmt_num(median_others)})")
        else:
            st.markdown("**Data hilang**")
            st.caption("Tidak tersedia pada tahun ini (tidak diganti 0)")

with m3:
    with st.container(border=True):
        total_exp = len(expected_countries)
        filled_cnt = len(present_valid)
        miss_cnt = len(missing_countries)
        st.caption(f"Kelengkapan Data {region_name.split(' (')[0]} ({selected_year})")
        st.markdown(f"**{filled_cnt} / {total_exp} negara**")
        if miss_cnt > 0:
            st.caption(f"{miss_cnt} negara tanpa data (tidak diganti 0)")
        else:
            st.caption("Lengkap 100% (tidak ada data hilang)")

# -----------------------------------------------------------------------------
# 4 Panel dalam Tab Terpisah (penuh lebar layar, minim scroll)
# -----------------------------------------------------------------------------
tab_p1, tab_p2, tab_p3, tab_p4 = st.tabs(
    [
        "P1 · Peringkat & Median",
        "P2 · Perbandingan & Tren",
        "P3 · Rincian & Ambang",
        "P4 · Hubungan Global",
    ]
)

# =============================================================================
# TAB 1 — P1: Ikhtisar & Seleksi Terkoordinasi
# =============================================================================
with tab_p1:
    c_head, c_btn = st.columns([4.5, 1.1], vertical_alignment="center")
    with c_head:
        st.markdown(f"#### P1 · Peringkat & Jarak dari Median ({selected_year})")
        st.caption(
            f"**Interaksi terkoordinasi:** Klik titik negara mana saja di grafik ini untuk mengubah fokus "
            f"pada **P2, P3, dan P4** sekaligus. Fokus saat ini: **{selected_country}** · Satuan: **{unit_mode}**."
        )
    with c_btn:
        if selected_country != "Indonesia":
            if st.button("Reset: Indonesia", use_container_width=True):
                st.session_state["selected_country"] = "Indonesia"
                st.session_state["last_p1_click"] = None
                st.session_state["p1_key_ver"] += 1
                st.rerun()

    if df_p1_plot.empty:
        st.warning(f"Tidak ada data valid untuk {active_label} pada tahun {selected_year}.")
    else:
        fig_p1 = go.Figure()

        for _, r in df_p1_plot.iterrows():
            line_col = COLOR_SELECTED if r["country"] == selected_country else "#CBD5E1"
            line_w = 3.2 if r["country"] == selected_country else 1.8
            fig_p1.add_trace(
                go.Scatter(
                    x=[median_region, r[active_col]],
                    y=[r["country"], r["country"]],
                    mode="lines",
                    line=dict(color=line_col, width=line_w),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

        x_max = df_p1_plot[active_col].max()
        x_min = min(0, df_p1_plot[active_col].min())

        dot_colors = [
            COLOR_SELECTED if c == selected_country else COLOR_ASEAN
            for c in df_p1_plot["country"]
        ]
        dot_sizes = [14 if c == selected_country else 11 for c in df_p1_plot["country"]]
        diffs = df_p1_plot[active_col] - median_region

        text_pos = []
        text_lbl = []
        for v in df_p1_plot[active_col]:
            if v < median_region and v > x_max * 0.16:
                text_pos.append("middle left")
                text_lbl.append(f"{fmt_num(v, 1)} ")
            else:
                text_pos.append("middle right")
                text_lbl.append(f" {fmt_num(v, 1)}")

        fig_p1.add_trace(
            go.Scatter(
                x=df_p1_plot[active_col],
                y=df_p1_plot["country"],
                mode="markers+text",
                marker=dict(color=dot_colors, size=dot_sizes, line=dict(color="white", width=1.2)),
                text=text_lbl,
                textposition=text_pos,
                textfont=dict(size=11, color="#334155"),
                cliponaxis=False,
                customdata=np.stack([diffs], axis=-1),
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    f"{active_label}: %{{x:,.2f}}<br>"
                    "Selisih dr median: %{customdata[0]:+,.2f}<extra></extra>"
                ),
                name="Negara",
                showlegend=False,
            )
        )

        fig_p1.add_vline(
            x=median_region,
            line_dash="dash",
            line_color="#475569",
            line_width=1.5,
        )
        fig_p1.add_annotation(
            x=median_region,
            y=1.06,
            yref="paper",
            text=f"Median: {fmt_num(median_region, 1)}",
            showarrow=False,
            font=dict(size=11, color="#0F172A"),
            bgcolor="#F1F5F9",
            borderpad=3,
        )

        fig_p1.update_layout(
            height=max(380, 30 * len(df_p1_plot) + 80),
            margin=dict(l=10, r=55, t=42, b=45),
            xaxis_title=active_label,
            yaxis_title="",
            xaxis=dict(
                range=[x_min, x_max * 1.15],
                showgrid=True,
                gridcolor="#F1F5F9",
                zeroline=False,
            ),
            yaxis=dict(showgrid=False),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            hovermode="closest",
            clickmode="event+select",
        )

        st.plotly_chart(
            fig_p1,
            key=p1_widget_key,
            on_select="rerun",
            selection_mode="points",
            use_container_width=True,
            config=PLOT_CONFIG,
        )

    if missing_countries and region_isos is not None:
        st.info(
            f"**Data hilang pada {selected_year} (tidak diganti 0):** "
            + ", ".join(missing_countries)
        )

# =============================================================================
# TAB 2 — P2: Perbandingan & Tren Multi-Tahun
# =============================================================================
with tab_p2:
    c_p2_h, c_p2_m = st.columns([2.2, 2.0], vertical_alignment="center")
    with c_p2_h:
        st.markdown(f"#### P2 · Perbandingan & Tren ({year_range[0]}–{year_range[1]})")
    with c_p2_m:
        p2_mode = st.radio(
            "Mode tampilan P2",
            options=[
                "Fokus vs Median Lainnya",
                "Deteksi Naik 2 Tahun Berturut-turut",
            ],
            horizontal=True,
            label_visibility="collapsed",
        )

    df_p2 = df_region[df_region["year"].between(year_range[0], year_range[1])].copy()
    dtick_p2 = 1 if (year_range[1] - year_range[0]) <= 15 else 2

    if p2_mode == "Fokus vs Median Lainnya":
        if pd.notna(sel_val) and pd.notna(median_others):
            posisi = (
                "lebih rendah"
                if sel_val < median_others
                else ("lebih tinggi" if sel_val > median_others else "sama")
            )
            st.caption(
                f"Pada **{selected_year}**, **{selected_country}** ({fmt_num(sel_val)} {active_unit}) "
                f"**{posisi}** daripada median negara {region_name.split(' (')[0]} lainnya "
                f"({fmt_num(median_others)} {active_unit}, selisih {fmt_num(sel_val - median_others)})."
            )
        else:
            st.caption(f"Data **{selected_country}** tidak tersedia pada tahun {selected_year} (garis terputus).")

        full_years = pd.DataFrame({"year": range(year_range[0], year_range[1] + 1)})

        sel_ts = full_years.merge(
            df_p2[df_p2["country"] == selected_country][["year", active_col]],
            on="year",
            how="left",
        )
        med_others_ts = (
            df_p2[df_p2["country"] != selected_country]
            .groupby("year", as_index=False)[active_col]
            .median()
            .rename(columns={active_col: "median_others"})
        )
        med_others_ts = full_years.merge(med_others_ts, on="year", how="left")

        fig_p2 = go.Figure()

        if region_isos is not None:
            for c_name in sorted(df_p2["country"].unique()):
                if c_name == selected_country:
                    continue
                sub_c = full_years.merge(
                    df_p2[df_p2["country"] == c_name][["year", active_col]],
                    on="year",
                    how="left",
                )
                fig_p2.add_trace(
                    go.Scatter(
                        x=sub_c["year"],
                        y=sub_c[active_col],
                        mode="lines",
                        line=dict(color="#E2E8F0", width=1.3),
                        connectgaps=False,
                        name=c_name,
                        hovertemplate=f"{c_name} (%{{x}}): %{{y:,.2f}}<extra></extra>",
                        showlegend=False,
                    )
                )

        fig_p2.add_trace(
            go.Scatter(
                x=med_others_ts["year"],
                y=med_others_ts["median_others"],
                mode="lines+markers",
                line=dict(color="#334155", width=2.3, dash="dash"),
                marker=dict(size=6),
                connectgaps=False,
                name="Median kawasan lainnya",
                hovertemplate="Median lainnya (%{x}): %{y:,.2f}<extra></extra>",
            )
        )

        fig_p2.add_trace(
            go.Scatter(
                x=sel_ts["year"],
                y=sel_ts[active_col],
                mode="lines+markers",
                line=dict(color=COLOR_SELECTED, width=3.2),
                marker=dict(size=7),
                connectgaps=False,
                name=selected_country,
                hovertemplate=f"<b>{selected_country}</b> (%{{x}}): %{{y:,.2f}}<extra></extra>",
            )
        )

    else:
        end_y = selected_year if selected_year >= year_range[0] + 2 else year_range[1]
        y_prev2, y_prev1, y_curr = end_y - 2, end_y - 1, end_y

        piv = df_region[df_region["year"].isin([y_prev2, y_prev1, y_curr])].pivot(
            index="country", columns="year", values=active_col
        )
        rising_countries = []
        if all(y in piv.columns for y in [y_prev2, y_prev1, y_curr]):
            mask_complete = piv[[y_prev2, y_prev1, y_curr]].notna().all(axis=1)
            mask_rising = mask_complete & (piv[y_prev1] > piv[y_prev2]) & (piv[y_curr] > piv[y_prev1])
            rising_countries = sorted(piv[mask_rising].index.tolist())

        if rising_countries:
            st.caption(
                f"**{len(rising_countries)} negara naik 2 tahun berturut-turut ({y_prev2}→{y_prev1}→{y_curr}):** "
                f"**{', '.join(rising_countries)}**"
            )
        else:
            st.caption(f"Tidak ada negara dengan kenaikan 2 tahun berturut-turut pada {y_prev2}–{y_curr}.")

        full_years = pd.DataFrame({"year": range(max(year_range[0], y_prev2 - 2), y_curr + 1)})
        fig_p2 = go.Figure()

        plot_list = (
            rising_countries + ([selected_country] if selected_country not in rising_countries else [])
            if region_isos is None
            else sorted(df_region["country"].unique())
        )

        for c_name in plot_list:
            sub_c = full_years.merge(
                df_region[df_region["country"] == c_name][["year", active_col]],
                on="year",
                how="left",
            )
            is_rising = c_name in rising_countries
            fig_p2.add_trace(
                go.Scatter(
                    x=sub_c["year"],
                    y=sub_c[active_col],
                    mode="lines+markers" if is_rising else "lines",
                    line=dict(
                        color=COLOR_ALERT if is_rising else "#CBD5E1",
                        width=3.0 if is_rising else 1.4,
                    ),
                    marker=dict(size=7) if is_rising else None,
                    connectgaps=False,
                    name=c_name,
                    showlegend=is_rising,
                    hovertemplate=f"<b>{c_name}</b> (%{{x}}): %{{y:,.2f}}<extra></extra>",
                )
            )
            last_valid = sub_c.dropna(subset=[active_col]).tail(1)
            if is_rising and not last_valid.empty:
                fig_p2.add_annotation(
                    x=last_valid["year"].iloc[0],
                    y=last_valid[active_col].iloc[0],
                    text=f" {c_name}",
                    xanchor="left",
                    showarrow=False,
                    font=dict(size=11, color=COLOR_ALERT),
                )

        fig_p2.add_vrect(
            x0=y_prev2,
            x1=y_curr,
            fillcolor="#FEE2E2",
            opacity=0.3,
            line_width=0,
            annotation_text=f"Jendela {y_prev2}–{y_curr}",
            annotation_position="top left",
            annotation_font=dict(size=10, color="#991B1B"),
        )

    if year_range[1] == 2025 and p2_mode == "Fokus vs Median Lainnya":
        fig_p2.add_vrect(
            x0=2024.5,
            x1=2025.2,
            fillcolor="#E2E8F0",
            opacity=0.5,
            line_width=0,
            annotation_text="2025 parsial",
            annotation_position="top left",
            annotation_font=dict(size=10, color="#475569"),
        )

    fig_p2.update_layout(
        height=400,
        margin=dict(l=10, r=75, t=35, b=45),
        xaxis_title="Tahun",
        yaxis_title=active_label,
        xaxis=dict(dtick=dtick_p2, tickangle=0, showgrid=True, gridcolor="#F1F5F9"),
        yaxis=dict(showgrid=True, gridcolor="#E2E8F0"),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="left", x=0),
        hovermode="x unified",
    )
    st.plotly_chart(fig_p2, use_container_width=True, config=PLOT_CONFIG)

# =============================================================================
# TAB 3 — P3: Rincian Tahunan & Audit Ambang Negara Terpilih
# =============================================================================
with tab_p3:
    c_p3_h, c_p3_v = st.columns([2.2, 2.0], vertical_alignment="center")
    with c_p3_h:
        st.markdown(f"#### P3 · Rincian Tahunan & Audit Ambang — {selected_country}")
    with c_p3_v:
        p3_view = st.radio(
            "Tampilan P3",
            options=["Audit Ambang Tahunan", "Bauran Listrik & Tabel Rinci"],
            horizontal=True,
            label_visibility="collapsed",
        )

    full_years_p3 = pd.DataFrame({"year": range(year_range[0], year_range[1] + 1)})
    df_sel_p3 = full_years_p3.merge(
        df[(df["country"] == selected_country) & (df["year"].between(year_range[0], year_range[1]))],
        on="year",
        how="left",
    )
    dtick_p3 = 1 if (year_range[1] - year_range[0]) <= 15 else 2

    if p3_view == "Audit Ambang Tahunan":
        c_ind, c_thr, c_pad = st.columns([1.8, 1.1, 1.6])
        with c_ind:
            p3_metric = st.selectbox(
                "Indikator audit ambang",
                options=[
                    "Pangsa Listrik Batu Bara (%)",
                    "Intensitas Karbon (gCO₂eq/kWh)",
                    "Pangsa Listrik EBT (%)",
                ],
                index=0,
            )

        p3_map = {
            "Pangsa Listrik Batu Bara (%)": ("coal_electricity_share_pct", 60.0, 0.0, 100.0, 1.0, "%"),
            "Intensitas Karbon (gCO₂eq/kWh)": ("electricity_carbon_intensity_gco2eq_per_kwh", 600.0, 0.0, 1000.0, 10.0, "gCO₂eq/kWh"),
            "Pangsa Listrik EBT (%)": ("renewables_electricity_share_pct", 23.0, 0.0, 100.0, 1.0, "%"),
        }
        p3_col, default_thr, min_thr, max_thr, step_thr, p3_unit = p3_map[p3_metric]

        with c_thr:
            threshold = st.number_input(
                f"Ambang batas ({p3_unit})",
                min_value=min_thr,
                max_value=max_thr,
                value=default_thr,
                step=step_thr,
            )

        exceed_df = df_sel_p3[df_sel_p3[p3_col] > threshold]
        exceed_years = exceed_df["year"].astype(int).tolist()
        missing_p3_years = df_sel_p3[df_sel_p3[p3_col].isna()]["year"].astype(int).tolist()

        if exceed_years:
            st.caption(
                f"**Hasil audit ({year_range[0]}–{year_range[1]}):** **{selected_country}** melewati ambang "
                f"**> {fmt_num(threshold, 1)} {p3_unit}** sebanyak **{len(exceed_years)} tahun**: "
                f"**{', '.join(map(str, exceed_years))}**."
            )
        else:
            st.caption(
                f"**Hasil audit ({year_range[0]}–{year_range[1]}):** **{selected_country}** tidak pernah melewati ambang "
                f"**> {fmt_num(threshold, 1)} {p3_unit}** (0 tahun)."
            )

        bar_colors = []
        for val in df_sel_p3[p3_col]:
            if pd.isna(val):
                bar_colors.append("rgba(0,0,0,0)")
            elif val > threshold:
                bar_colors.append(COLOR_ALERT)
            else:
                bar_colors.append("#94A3B8")

        fig_p3 = go.Figure()
        fig_p3.add_trace(
            go.Bar(
                x=df_sel_p3["year"],
                y=df_sel_p3[p3_col],
                marker_color=bar_colors,
                text=[fmt_num(v, 1) if pd.notna(v) else "" for v in df_sel_p3[p3_col]],
                textposition="outside",
                textfont=dict(size=11, color="#334155"),
                cliponaxis=False,
                hovertemplate="Tahun %{x}<br>" + p3_metric + ": %{y:,.2f}<extra></extra>",
            )
        )

        for my in missing_p3_years:
            fig_p3.add_vrect(
                x0=my - 0.4,
                x1=my + 0.4,
                fillcolor="#E2E8F0",
                opacity=0.6,
                line_width=0,
                annotation_text="Hilang",
                annotation_position="inside top",
                annotation_font=dict(size=10, color="#64748B"),
            )

        fig_p3.add_hline(
            y=threshold,
            line_dash="dash",
            line_color="#475569",
            line_width=1.6,
            annotation_text=f"Ambang: {fmt_num(threshold, 1)} {p3_unit}",
            annotation_position="top right",
            annotation_font=dict(size=11, color="#0F172A"),
        )

        ymax_p3 = max(
            df_sel_p3[p3_col].max(skipna=True) if df_sel_p3[p3_col].notna().any() else threshold,
            threshold,
        )
        fig_p3.update_layout(
            height=350,
            margin=dict(l=10, r=15, t=30, b=40),
            xaxis=dict(title="Tahun", dtick=dtick_p3, tickangle=0, showgrid=False),
            yaxis=dict(
                title=p3_metric,
                range=[0, ymax_p3 * 1.22],
                showgrid=True,
                gridcolor="#E2E8F0",
                zeroline=False,
            ),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
        )
        st.plotly_chart(fig_p3, use_container_width=True, config=PLOT_CONFIG)

        if missing_p3_years:
            st.caption(
                f"Tahun tanpa data untuk {selected_country} (diarsir, tidak diganti 0): "
                f"{', '.join(map(str, missing_p3_years))}."
            )

    else:
        c_mix, c_tbl = st.columns([1.25, 1.0], gap="medium")
        with c_mix:
            mix_cols = [
                ("coal_electricity_share_pct", "Batu Bara", "#334155"),
                ("gas_electricity_share_pct", "Gas", "#64748B"),
                ("oil_electricity_share_pct", "Minyak", "#94A3B8"),
                ("hydro_electricity_share_pct", "Hidro", "#0284C7"),
                ("solar_electricity_share_pct", "Surya", "#F59E0B"),
                ("wind_electricity_share_pct", "Angin", "#10B981"),
                ("bioenergy_electricity_share_pct", "Bioenergi", "#84CC16"),
                ("nuclear_electricity_share_pct", "Nuklir", "#8B5CF6"),
            ]
            fig_mix = go.Figure()
            for col_m, lbl_m, clr_m in mix_cols:
                fig_mix.add_trace(
                    go.Bar(
                        x=df_sel_p3["year"],
                        y=df_sel_p3[col_m],
                        name=lbl_m,
                        marker_color=clr_m,
                    )
                )
            fig_mix.update_layout(
                barmode="stack",
                height=360,
                margin=dict(l=10, r=10, t=40, b=35),
                xaxis=dict(title="Tahun", dtick=dtick_p3, tickangle=0, showgrid=False),
                yaxis=dict(title="Pangsa Bauran (%)", range=[0, 105], showgrid=True, gridcolor="#E2E8F0"),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
            )
            st.plotly_chart(fig_mix, use_container_width=True, config=PLOT_CONFIG)

        with c_tbl:
            tbl = df_sel_p3[
                [
                    "year",
                    "electricity_carbon_intensity_gco2eq_per_kwh",
                    "coal_electricity_share_pct",
                    "renewables_electricity_share_pct",
                    "electricity_emissions_mtco2eq",
                ]
            ].copy()
            tbl.columns = [
                "Tahun",
                "Karbon (gCO₂/kWh)",
                "Batu Bara (%)",
                "EBT (%)",
                "Emisi (MtCO₂)",
            ]
            for c in tbl.columns[1:]:
                tbl[c] = tbl[c].apply(lambda v: fmt_num(v, 2))
            st.dataframe(tbl, use_container_width=True, hide_index=True, height=350)

# =============================================================================
# TAB 4 — P4: Hubungan Antarvariabel Global
# =============================================================================
with tab_p4:
    st.markdown(f"#### P4 · Hubungan Antarvariabel Global ({selected_year})")

    c_x, c_log, c_pad4 = st.columns([2.0, 1.0, 1.5], vertical_alignment="bottom")
    with c_x:
        x_choice = st.selectbox(
            "Variabel sumbu X",
            options=list(SCATTER_X_OPTIONS.keys()),
            index=0,
        )
    x_col, x_label = SCATTER_X_OPTIONS[x_choice]
    y_col = "electricity_carbon_intensity_gco2eq_per_kwh"
    y_label = "Intensitas Karbon Listrik (gCO₂eq/kWh)"

    with c_log:
        use_log_x = st.checkbox(
            "Skala log (X)",
            value=False,
            disabled=(x_col != "electricity_demand_per_capita_kwh"),
            help="Berguna untuk sebaran kebutuhan listrik per kapita yang sangat miring.",
        )

    df_p4 = df[df["year"] == selected_year][
        ["country", "iso_code", "is_asean", x_col, y_col, "electricity_demand_twh"]
    ].dropna(subset=[x_col, y_col]).copy()

    if len(df_p4) < 3:
        st.warning("Data tidak cukup untuk menampilkan hubungan pada tahun terpilih.")
    else:
        r_pearson = df_p4[x_col].corr(df_p4[y_col], method="pearson")
        r_spearman = df_p4[x_col].rank().corr(df_p4[y_col].rank())

        arah = (
            "negatif kuat" if r_pearson <= -0.6
            else ("negatif sedang" if r_pearson <= -0.3
            else ("positif kuat" if r_pearson >= 0.6
            else ("positif sedang" if r_pearson >= 0.3 else "sangat lemah / hampir tidak ada hubungan")))
        )
        st.caption(
            f"**n = {len(df_p4)} negara ({selected_year})** · Korelasi Pearson **r = {fmt_num(r_pearson, 2)}**, "
            f"Spearman **ρ = {fmt_num(r_spearman, 2)}** ({arah}). "
            f"Biru = ASEAN · Oranye = **{selected_country}** (fokus dari P1)."
        )

        df_other = df_p4[(~df_p4["is_asean"]) & (df_p4["country"] != selected_country)]
        df_asean_pts = df_p4[(df_p4["is_asean"]) & (df_p4["country"] != selected_country)]
        df_sel_pt = df_p4[df_p4["country"] == selected_country]

        fig_p4 = go.Figure()

        fig_p4.add_trace(
            go.Scatter(
                x=df_other[x_col],
                y=df_other[y_col],
                mode="markers",
                marker=dict(color="#CBD5E1", size=7.5, opacity=0.75),
                name="Negara lain",
                text=df_other["country"],
                hovertemplate="<b>%{text}</b><br>" + x_label + ": %{x:,.1f}<br>" + y_label + ": %{y:,.1f}<extra></extra>",
            )
        )

        fig_p4.add_trace(
            go.Scatter(
                x=df_asean_pts[x_col],
                y=df_asean_pts[y_col],
                mode="markers",
                marker=dict(color=COLOR_ASEAN, size=10, line=dict(color="white", width=1)),
                name="ASEAN",
                text=df_asean_pts["country"],
                hovertemplate="<b>%{text} (ASEAN)</b><br>" + x_label + ": %{x:,.1f}<br>" + y_label + ": %{y:,.1f}<extra></extra>",
            )
        )

        if not df_sel_pt.empty:
            fig_p4.add_trace(
                go.Scatter(
                    x=df_sel_pt[x_col],
                    y=df_sel_pt[y_col],
                    mode="markers+text",
                    marker=dict(color=COLOR_SELECTED, size=14, line=dict(color="white", width=1.5)),
                    text=df_sel_pt["country"],
                    textposition="top center",
                    textfont=dict(size=12, color=COLOR_SELECTED),
                    cliponaxis=False,
                    name=f"Fokus ({selected_country})",
                    hovertemplate="<b>%{text} (Terpilih)</b><br>" + x_label + ": %{x:,.1f}<br>" + y_label + ": %{y:,.1f}<extra></extra>",
                )
            )

        if not use_log_x:
            slope, intercept = np.polyfit(df_p4[x_col], df_p4[y_col], 1)
            x_line = np.linspace(df_p4[x_col].min(), df_p4[x_col].max(), 50)
            y_line = slope * x_line + intercept
            fig_p4.add_trace(
                go.Scatter(
                    x=x_line,
                    y=y_line,
                    mode="lines",
                    line=dict(color="#475569", width=1.6, dash="dot"),
                    name="Tren linier",
                    hoverinfo="skip",
                )
            )

        fig_p4.update_layout(
            height=385,
            margin=dict(l=10, r=15, t=35, b=45),
            xaxis_title=x_label + (" (skala log)" if use_log_x else ""),
            yaxis_title=y_label,
            xaxis=dict(
                type="log" if use_log_x else "linear",
                showgrid=True,
                gridcolor="#F1F5F9",
                zeroline=False,
            ),
            yaxis=dict(showgrid=True, gridcolor="#E2E8F0", zeroline=False),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
            hovermode="closest",
        )
        st.plotly_chart(fig_p4, use_container_width=True, config=PLOT_CONFIG)
