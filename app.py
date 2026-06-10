# ============================================================
# app.py — World Cup 2026 betting-support dashboard
# Reads wc2026_players.csv and wc2026_countries.csv (same folder).
# Run:  streamlit run app.py
#
# Data sources:
#   - FIFA ranking (1 Apr 2026) + group draw  -> static
#   - Squad market values                     -> Transfermarkt (validated)
#   - Recent form (last 10)                   -> martj42/international_results
#   - WC pedigree                             -> historical (through 2022)
# ============================================================
import os
import pandas as pd
import numpy as np
import streamlit as st
import altair as alt

st.set_page_config(page_title="Mundial 2026 — Dashboard de Apuestas",
                   page_icon="⚽", layout="wide")

# ----------------------------- Data -----------------------------
@st.cache_data
def load_data():
    players = pd.read_csv("wc2026_players.csv")
    countries = pd.read_csv("wc2026_countries.csv")
    # Coerce booleans (CSV round-trip can turn them into strings)
    for col in ["Has_Club_Stats", "In_Top5", "Is_Captain"]:
        if col in players.columns:
            players[col] = players[col].astype(str).str.lower().isin(["true", "1"])
    if "is_debutant" in countries.columns:
        countries["is_debutant"] = countries["is_debutant"].astype(str).str.lower().isin(["true", "1"])
    return players, countries

if not (os.path.exists("wc2026_players.csv") and os.path.exists("wc2026_countries.csv")):
    st.error("No encuentro wc2026_players.csv / wc2026_countries.csv. "
             "Corre el dashboard desde la carpeta donde están los CSVs.")
    st.stop()

players, countries = load_data()

# Teams with thin league coverage -> club-based stats understate them.
LOW_COV_THRESHOLD = 8
countries["low_coverage"] = countries["n_with_club_stats"] < LOW_COV_THRESHOLD
low_cov_teams = countries.loc[countries["low_coverage"], "Country"].tolist()

GROUP_ORDER = list("ABCDEFGHIJKL")

def fmt_value(m):
    return "—" if pd.isna(m) else f"€{m:,.1f}m"

# ----------------------------- Sidebar -----------------------------
st.sidebar.title("⚽ Mundial 2026")
st.sidebar.caption("Dashboard de apoyo a apuestas")
view = st.sidebar.radio("Vista", [
    "Comparador de selecciones",
    "Análisis por grupo",
    "Ranking de selecciones",
    "Buscador de jugadores",
    "Goleadores",
])
st.sidebar.markdown("---")
st.sidebar.caption(
    "Ranking FIFA: 1 abr 2026 · Valores: Transfermarkt · "
    "Forma: últimos 10 internacionales · Histórico: hasta 2022."
)
if low_cov_teams:
    st.sidebar.warning(
        "Cobertura de stats de club limitada (sus jugadores juegan en ligas no "
        "cubiertas). Para estas usa ranking FIFA + valor + forma, no los goles de "
        "club: " + ", ".join(low_cov_teams)
    )

# ============================================================
# VIEW 1 — Comparador de selecciones
# ============================================================
if view == "Comparador de selecciones":
    st.header("Comparador de selecciones")
    default = countries.sort_values("squad_value_m", ascending=False)["Country"].head(3).tolist()
    picks = st.multiselect("Selecciones a comparar", countries["Country"].tolist(), default=default)

    if not picks:
        st.info("Elige al menos una selección.")
        st.stop()

    sub = countries[countries["Country"].isin(picks)].set_index("Country").loc[picks]

    # Comparison table (metrics as rows, teams as columns)
    rows = {
        "Ranking FIFA": sub["fifa_rank"].astype(int).astype(str),
        "Grupo": sub["group"],
        "Valor de plantel": sub["squad_value_m"].map(fmt_value),
        "Edad media": sub["avg_age"].round(1).astype(str),
        "% en top-5 ligas": sub["pct_in_top5"].round(0).astype(int).astype(str) + "%",
        "Forma (últimos 10)": sub["last10_form"],
        "Puntos/partido": sub["last10_ppg"].round(2).astype(str),
        "Dif. goles (10)": sub["last10_gd"].map(lambda x: f"{int(x):+d}"),
        "Goles int. plantel": sub["total_intl_goals"].astype(int).astype(str),
        "Participaciones": sub["wc_appearances"].astype(int).astype(str),
        "Títulos": sub["wc_titles"].astype(int).astype(str),
        "Mejor resultado": sub["wc_best_finish"],
    }
    table = pd.DataFrame(rows).T
    table.columns = picks
    st.dataframe(table, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Valor de plantel (€m)")
        chart_df = sub.reset_index()[["Country", "squad_value_m"]]
        st.altair_chart(
            alt.Chart(chart_df).mark_bar().encode(
                x=alt.X("squad_value_m:Q", title="€m"),
                y=alt.Y("Country:N", sort="-x", title=None),
                tooltip=["Country", "squad_value_m"],
            ).properties(height=60 + 40 * len(picks)),
            use_container_width=True,
        )
    with c2:
        st.subheader("Forma — puntos por partido")
        chart_df = sub.reset_index()[["Country", "last10_ppg"]]
        st.altair_chart(
            alt.Chart(chart_df).mark_bar(color="#2c8c5a").encode(
                x=alt.X("last10_ppg:Q", title="ppg (máx 3)", scale=alt.Scale(domain=[0, 3])),
                y=alt.Y("Country:N", sort="-x", title=None),
                tooltip=["Country", "last10_ppg"],
            ).properties(height=60 + 40 * len(picks)),
            use_container_width=True,
        )

    if any(t in low_cov_teams for t in picks):
        st.caption("⚠️ Alguna selección tiene cobertura de stats de club limitada; "
                   "apóyate en ranking, valor y forma.")

# ============================================================
# VIEW 2 — Análisis por grupo
# ============================================================
elif view == "Análisis por grupo":
    st.header("Análisis por grupo")

    # Group-strength summary (lower avg rank = stronger; higher value = stronger)
    gstats = (countries.groupby("group")
              .agg(avg_rank=("fifa_rank", "mean"),
                   total_value=("squad_value_m", "sum"),
                   avg_ppg=("last10_ppg", "mean"))
              .reindex(GROUP_ORDER).reset_index())
    gstats["avg_rank"] = gstats["avg_rank"].round(1)
    gstats["total_value"] = gstats["total_value"].round(0)
    gstats["avg_ppg"] = gstats["avg_ppg"].round(2)

    st.subheader("Fuerza relativa de cada grupo")
    st.caption("Menor ranking medio = grupo más duro. Mayor valor total = más caro.")
    st.altair_chart(
        alt.Chart(gstats).mark_bar().encode(
            x=alt.X("group:N", title="Grupo", sort=GROUP_ORDER),
            y=alt.Y("avg_rank:Q", title="Ranking FIFA medio (menor = más fuerte)"),
            color=alt.Color("avg_rank:Q", scale=alt.Scale(scheme="redyellowgreen", reverse=True), legend=None),
            tooltip=["group", "avg_rank", "total_value", "avg_ppg"],
        ).properties(height=300),
        use_container_width=True,
    )

    g = st.selectbox("Detalle de grupo", GROUP_ORDER)
    gd = (countries[countries["group"] == g]
          .sort_values("fifa_rank")
          [["Country", "fifa_rank", "squad_value_m", "last10_ppg", "last10_form",
            "wc_titles", "wc_best_finish", "is_debutant"]])
    show = gd.rename(columns={
        "Country": "Selección", "fifa_rank": "Rk FIFA", "squad_value_m": "Valor €m",
        "last10_ppg": "ppg", "last10_form": "Forma", "wc_titles": "Títulos",
        "wc_best_finish": "Mejor result.", "is_debutant": "Debutante",
    })
    st.subheader(f"Grupo {g}")
    st.dataframe(show, use_container_width=True, hide_index=True)

    st.altair_chart(
        alt.Chart(gd).mark_bar().encode(
            x=alt.X("squad_value_m:Q", title="Valor de plantel (€m)"),
            y=alt.Y("Country:N", sort="-x", title=None),
            color=alt.Color("last10_ppg:Q", scale=alt.Scale(scheme="greens"), title="ppg"),
            tooltip=["Country", "squad_value_m", "last10_ppg", "fifa_rank"],
        ).properties(height=200),
        use_container_width=True,
    )
    if any(t in low_cov_teams for t in gd["Country"]):
        flagged = [t for t in gd["Country"] if t in low_cov_teams]
        st.caption("⚠️ Cobertura limitada de stats de club: " + ", ".join(flagged))

# ============================================================
# VIEW 3 — Ranking de selecciones
# ============================================================
elif view == "Ranking de selecciones":
    st.header("Ranking de selecciones")

    col_map = {
        "Ranking FIFA": ("fifa_rank", True),                  # ascending: 1 is best
        "Valor de plantel": ("squad_value_m", False),
        "Forma (puntos/partido)": ("last10_ppg", False),
        "Goles internacionales": ("total_intl_goals", False),
        "Participaciones en Mundiales": ("wc_appearances", False),
    }
    metric = st.selectbox("Ordenar por", list(col_map.keys()))
    col, asc = col_map[metric]

    tbl = (countries.sort_values(col, ascending=asc)
           [["Country", "group", "fifa_rank", "squad_value_m", "value_rank",
             "avg_age", "pct_in_top5", "last10_form", "last10_ppg",
             "wc_titles", "wc_best_finish"]]
           .rename(columns={
               "Country": "Selección", "group": "Gr", "fifa_rank": "Rk FIFA",
               "squad_value_m": "Valor €m", "value_rank": "Rk valor", "avg_age": "Edad",
               "pct_in_top5": "% top-5", "last10_form": "Forma", "last10_ppg": "ppg",
               "wc_titles": "Títulos", "wc_best_finish": "Mejor result."}))
    st.dataframe(tbl, use_container_width=True, hide_index=True, height=520)

    st.subheader("Valor vs forma — ¿quién rinde por encima/debajo de su plantilla?")
    st.caption("Arriba-izquierda: en forma pero baratas (valor). Abajo-derecha: caras pero flojas (cuidado).")
    scatter = countries.dropna(subset=["squad_value_m", "last10_ppg"])
    base = alt.Chart(scatter).encode(
        x=alt.X("squad_value_m:Q", title="Valor de plantel (€m, escala log)",
                scale=alt.Scale(type="log")),
        y=alt.Y("last10_ppg:Q", title="Forma (puntos/partido)"),
        color=alt.Color("group:N", title="Grupo"),
        tooltip=["Country", "fifa_rank", "squad_value_m", "last10_ppg", "last10_form"],
    )
    st.altair_chart(
        (base.mark_circle(size=110) + base.mark_text(dy=-10, fontSize=9).encode(text="Country:N"))
        .properties(height=460).interactive(),
        use_container_width=True,
    )
    if low_cov_teams:
        st.caption("⚠️ Cobertura de stats de club limitada (no afecta valor/forma): "
                   + ", ".join(low_cov_teams))

# ============================================================
# VIEW 4 — Buscador de jugadores
# ============================================================
elif view == "Buscador de jugadores":
    st.header("Buscador de jugadores")

    c1, c2, c3 = st.columns(3)
    with c1:
        f_country = st.multiselect("Selección", sorted(players["Country"].unique()))
        f_pos = st.multiselect("Posición", sorted(players["Pos_Group"].dropna().unique()))
    with c2:
        tiers = sorted(players["League_Tier"].dropna().unique())
        f_tier = st.multiselect("Tier de liga (1 = top)", tiers)
        min_val = st.slider("Valor mínimo (€m)", 0.0,
                            float(np.nanmax(players["MarketValue_M"])), 0.0, 0.5)
    with c3:
        name_q = st.text_input("Buscar por nombre")
        only_stats = st.checkbox("Solo con stats de club")

    df = players.copy()
    if f_country: df = df[df["Country"].isin(f_country)]
    if f_pos:     df = df[df["Pos_Group"].isin(f_pos)]
    if f_tier:    df = df[df["League_Tier"].isin(f_tier)]
    if name_q:    df = df[df["Player"].str.contains(name_q, case=False, na=False)]
    if only_stats: df = df[df["Has_Club_Stats"] == True]
    df = df[(df["MarketValue_M"].fillna(0) >= min_val)]

    df = df.sort_values("MarketValue_M", ascending=False, na_position="last")
    cols = ["Player", "Country", "Pos.", "Age", "Club", "League_Clean", "League_Tier",
            "MarketValue_M", "Intl_Caps", "Intl_Goals", "Club_Goals", "Club_Min"]
    show = df[cols].rename(columns={
        "Player": "Jugador", "Country": "Selección", "Pos.": "Pos", "Age": "Edad",
        "League_Clean": "Liga", "League_Tier": "Tier", "MarketValue_M": "Valor €m",
        "Intl_Caps": "Partidos int.", "Intl_Goals": "Goles int.",
        "Club_Goals": "Goles club", "Club_Min": "Min club"})
    st.caption(f"{len(show)} jugadores")
    st.dataframe(show, use_container_width=True, hide_index=True, height=520)

# ============================================================
# VIEW 5 — Goleadores
# ============================================================
elif view == "Goleadores":
    st.header("Goleadores")
    st.caption("Goles en la temporada de club (solo ligas cubiertas). Para selecciones con "
               "cobertura limitada, complementa con los goles internacionales del plantel.")

    c1, c2, c3 = st.columns(3)
    with c1:
        f_country = st.multiselect("Selección", sorted(players["Country"].unique()), key="g_c")
    with c2:
        f_pos = st.multiselect("Posición", sorted(players["Pos_Group"].dropna().unique()), key="g_p")
    with c3:
        min_min = st.slider("Minutos mínimos de club", 0, 3000, 500, 100)

    df = players[players["Has_Club_Stats"] == True].copy()
    if f_country: df = df[df["Country"].isin(f_country)]
    if f_pos:     df = df[df["Pos_Group"].isin(f_pos)]
    df = df[df["Club_Min"].fillna(0) >= min_min]
    df = df.sort_values("Club_Goals", ascending=False)

    cols = ["Player", "Country", "Pos.", "Club", "League_Clean",
            "Club_Goals", "Club_Goals_per90", "Club_Min", "Intl_Goals", "MarketValue_M"]
    show = df[cols].rename(columns={
        "Player": "Jugador", "Country": "Selección", "Pos.": "Pos",
        "League_Clean": "Liga", "Club_Goals": "Goles", "Club_Goals_per90": "Goles/90",
        "Club_Min": "Minutos", "Intl_Goals": "Goles int.", "MarketValue_M": "Valor €m"})
    st.dataframe(show.head(50), use_container_width=True, hide_index=True, height=520)

    st.subheader("Top 15 por goles de club")
    top = df.head(15)[["Player", "Club_Goals"]]
    st.altair_chart(
        alt.Chart(top).mark_bar().encode(
            x=alt.X("Club_Goals:Q", title="Goles"),
            y=alt.Y("Player:N", sort="-x", title=None),
            tooltip=["Player", "Club_Goals"],
        ).properties(height=400),
        use_container_width=True,
    )
