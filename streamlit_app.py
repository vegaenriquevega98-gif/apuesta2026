import math
import time
import difflib
import unicodedata
from datetime import datetime, timezone, timedelta
import requests
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from google import genai

st.set_page_config(page_title="TuApuestas - Análisis Histórico, Casa Opuesta & IA", layout="wide")

MODELO_GEMINI_DEFAULT = "gemini-3.8-flash"
MODELO_GEMINI_FALLBACK = "gemini-3.5-flash-lite"
ZONA_HORARIA_LOCAL = timezone(timedelta(hours=-4))  # Hora Venezuela (UTC-4)

LIGAS = {
    # --- TOP 5 EUROPA ---
    "Premier League (Inglaterra)": {"tipo": "eu", "csv": "E0", "espn": "eng.1"},
    "LaLiga (España)": {"tipo": "eu", "csv": "SP1", "espn": "esp.1"},
    "Serie A (Italia)": {"tipo": "eu", "csv": "I1", "espn": "ita.1"},
    "Bundesliga (Alemania)": {"tipo": "eu", "csv": "D1", "espn": "ger.1"},
    "Ligue 1 (Francia)": {"tipo": "eu", "csv": "F1", "espn": "fra.1"},
    # --- OTRAS LIGAS EUROPEAS ---
    "Eredivisie (Países Bajos)": {"tipo": "eu", "csv": "N1", "espn": "ned.1"},
    "Primeira Liga (Portugal)": {"tipo": "eu", "csv": "P1", "espn": "por.1"},
    "Jupiler Pro League (Bélgica)": {"tipo": "eu", "csv": "B1", "espn": "bel.1"},
    "Süper Lig (Turquía)": {"tipo": "eu", "csv": "T1", "espn": "tur.1"},
    "Scottish Premiership (Escocia)": {"tipo": "eu", "csv": "SC0", "espn": "sco.1"},
    "Super League (Grecia)": {"tipo": "eu", "csv": "G1", "espn": "gre.1"},
    # --- SEGUNDAS DIVISIONES EUROPA ---
    "Championship (Inglaterra 2ª)": {"tipo": "eu", "csv": "E1", "espn": "eng.2"},
    "LaLiga 2 (España 2ª)": {"tipo": "eu", "csv": "SP2", "espn": "esp.2"},
    "Serie B (Italia 2ª)": {"tipo": "eu", "csv": "I2", "espn": "ita.2"},
    "2. Bundesliga (Alemania 2ª)": {"tipo": "eu", "csv": "D2", "espn": "ger.2"},
    # --- AMÉRICA ---
    "Brasileirão Serie A (Brasil)": {"tipo": "new", "csv": "BRA", "espn": "bra.1"},
    "Liga Profesional (Argentina)": {"tipo": "new", "csv": "ARG", "espn": "arg.1"},
    "Liga MX (México)": {"tipo": "new", "csv": "MEX", "espn": "mex.1"},
    "MLS (Estados Unidos)": {"tipo": "new", "csv": "USA", "espn": "usa.1"},
}

TEMPORADAS = {
    "2026/2027": "2627",
    "2025/2026": "2526",
    "2024/2025": "2425",
    "2023/2024": "2324",
    "2022/2023": "2223",
}

ALIASES_EQUIPOS = {
    # Inglaterra
    "manchester city": "Man City",
    "manchester united": "Man United",
    "nottingham forest": "Nott'm Forest",
    "newcastle united": "Newcastle",
    "wolverhampton wanderers": "Wolves",
    "tottenham hotspur": "Tottenham",
    "west ham united": "West Ham",
    "brighton & hove albion": "Brighton",
    "leicester city": "Leicester",
    "ipswich town": "Ipswich",
    "sheffield united": "Sheffield United",
    "leeds united": "Leeds",
    "west bromwich albion": "West Brom",
    "queens park rangers": "QPR",
    "blackburn rovers": "Blackburn",
    # España
    "atletico madrid": "Ath Madrid",
    "athletic club": "Ath Bilbao",
    "athletic bilbao": "Ath Bilbao",
    "real sociedad": "Sociedad",
    "real betis": "Betis",
    "rayo vallecano": "Vallecano",
    "celta vigo": "Celta",
    "deportivo alaves": "Alaves",
    "rcd espanyol": "Espanol",
    "sporting gijon": "Sp Gijon",
    "real zaragoza": "Zaragoza",
    "real oviedo": "Oviedo",
    # Italia
    "internazionale": "Inter",
    "inter milan": "Inter",
    "ac milan": "Milan",
    "as roma": "Roma",
    "hellas verona": "Verona",
    # Alemania
    "bayern munich": "Bayern Munich",
    "bayer leverkusen": "Leverkusen",
    "borussia dortmund": "Dortmund",
    "borussia monchengladbach": "M'gladbach",
    "eintracht frankfurt": "Ein Frankfurt",
    "vfb stuttgart": "Stuttgart",
    "sc freiburg": "Freiburg",
    "hamburger sv": "Hamburg",
    "fortuna dusseldorf": "Fortuna Dusseldorf",
    # Francia / Países Bajos / Portugal / Turquía
    "paris saint-germain": "Paris SG",
    "as monaco": "Monaco",
    "olympique marseille": "Marseille",
    "olympique lyonnais": "Lyon",
    "stade rennais": "Rennes",
    "as saint-etienne": "St Etienne",
    "psv eindhoven": "PSV",
    "feyenoord rotterdam": "Feyenoord",
    "az alkmaar": "AZ Alkmaar",
    "fc twente": "Twente",
    "sporting cp": "Sp Lisbon",
    "sporting lisbon": "Sp Lisbon",
    "sl benfica": "Benfica",
    "fc porto": "Porto",
    "sc braga": "Sp Braga",
    "vitoria guimaraes": "Guimaraes",
    "besiktas": "Besiktas",
    "fenerbahce": "Fenerbahce",
    "galatasaray": "Galatasaray",
    # América (Brasil / Argentina / México / MLS)
    "atletico mineiro": "Atletico-MG",
    "athletico paranaense": "Athletico-PR",
    "sao paulo": "Sao Paulo",
    "vasco da gama": "Vasco",
    "red bull bragantino": "Bragantino",
    "club america": "Club America",
    "guadalajara": "Guadalajara Chivas",
    "chivas guadalajara": "Guadalajara Chivas",
    "tigres uanl": "Tigres",
    "pumas unam": "U.N.A.M.- Pumas",
    "inter miami cf": "Inter Miami",
    "lafc": "Los Angeles FC",
    "la galaxy": "Los Angeles Galaxy",
}

BLOQUES_CUOTAS_1X2 = [
    ("Promedio Mercado", "AvgH", "AvgD", "AvgA"),
    ("Bet365", "B365H", "B365D", "B365A"),
    ("Pinnacle", "PSH", "PSD", "PSA"),
    ("Promedio Cierre", "AvgCH", "AvgCD", "AvgCA"),
    ("Bet365 Cierre", "B365CH", "B365CD", "B365CA"),
    ("Pinnacle Cierre", "PSCH", "PSCD", "PSCA"),
]

BLOQUES_CUOTAS_OU25 = [
    ("Promedio Mercado O/U 2.5", "Avg>2.5", "Avg<2.5"),
    ("Bet365 O/U 2.5", "B365>2.5", "B365<2.5"),
]


def normalizar_texto(texto: str) -> str:
    sin_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("utf-8")
    return sin_acentos.strip().lower()


def poisson_pmf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return (lam ** k) * math.exp(-lam) / math.factorial(k)


def formato_cuota(p: float) -> str:
    return f"{1/p:.2f}" if p > 0.01 else "N/A"


def consultar_gemini(client: genai.Client, modelo: str, prompt: str, reintentos: int = 2) -> str:
    modelos_a_probar = [modelo.strip()]
    if MODELO_GEMINI_FALLBACK not in modelos_a_probar:
        modelos_a_probar.append(MODELO_GEMINI_FALLBACK)

    ultimo_error = None
    for mod in modelos_a_probar:
        for intento in range(reintentos):
            try:
                resp = client.models.generate_content(
                    model=mod,
                    contents=prompt,
                )
                return resp.text
            except Exception as e:
                ultimo_error = e
                texto_error = str(e)
                es_temporal = (
                    ("503" in texto_error)
                    or ("UNAVAILABLE" in texto_error)
                    or ("429" in texto_error)
                    or ("404" in texto_error)
                )
                if es_temporal and intento < reintentos - 1 and ("404" not in texto_error):
                    time.sleep(1.5 * (intento + 1))
                    continue
                if es_temporal:
                    break
                raise ultimo_error
    raise ultimo_error


def calcular_ev_y_kelly(prob_modelo: float, cuota_casa: float, fraccion_kelly: float = 0.25) -> dict:
    if cuota_casa <= 1.0 or prob_modelo <= 0.0:
        return {
            "valido": False,
            "prob_imp": 0.0,
            "ev_pct": 0.0,
            "kelly_pct": 0.0,
            "edge_pct": 0.0,
            "cuota_justa": 1.0 / prob_modelo if prob_modelo > 0.01 else 0.0,
        }
    prob_imp = 1.0 / cuota_casa
    ev = (prob_modelo * cuota_casa) - 1.0
    b = cuota_casa - 1.0
    q = 1.0 - prob_modelo
    kelly_full = max(0.0, (b * prob_modelo - q) / b)
    return {
        "valido": True,
        "prob_imp": prob_imp,
        "ev_pct": ev * 100.0,
        "kelly_pct": kelly_full * fraccion_kelly * 100.0,
        "edge_pct": (prob_modelo - prob_imp) * 100.0,
        "cuota_justa": 1.0 / prob_modelo,
    }


def calcular_casa_opuesta_2vias(cuota_a: float, cuota_b: float, inversion: float) -> dict | None:
    if cuota_a <= 1.0 or cuota_b <= 1.0 or inversion <= 0:
        return None
    inv_a = 1.0 / cuota_a
    inv_b = 1.0 / cuota_b
    suma_inv = inv_a + inv_b
    margen_pct = (suma_inv - 1.0) * 100.0
    stake_a = inversion * (inv_a / suma_inv)
    stake_b = inversion * (inv_b / suma_inv)
    retorno = stake_a * cuota_a
    beneficio = retorno - inversion
    roi_pct = (beneficio / inversion) * 100.0
    return {
        "suma_inv": suma_inv,
        "margen_pct": margen_pct,
        "es_surebet": suma_inv < 1.0,
        "stake_a": stake_a,
        "stake_b": stake_b,
        "retorno": retorno,
        "beneficio": beneficio,
        "roi_pct": roi_pct,
        "p_novig_a": inv_a / suma_inv,
        "p_novig_b": inv_b / suma_inv,
    }


def calcular_casa_opuesta_3vias(c1: float, cx: float, c2: float, inversion: float) -> dict | None:
    if c1 <= 1.0 or cx <= 1.0 or c2 <= 1.0 or inversion <= 0:
        return None
    inv_1, inv_x, inv_2 = 1.0 / c1, 1.0 / cx, 1.0 / c2
    suma_inv = inv_1 + inv_x + inv_2
    margen_pct = (suma_inv - 1.0) * 100.0
    stake_1 = inversion * (inv_1 / suma_inv)
    stake_x = inversion * (inv_x / suma_inv)
    stake_2 = inversion * (inv_2 / suma_inv)
    retorno = inversion / suma_inv
    beneficio = retorno - inversion
    roi_pct = (beneficio / inversion) * 100.0
    return {
        "suma_inv": suma_inv,
        "margen_pct": margen_pct,
        "es_surebet": suma_inv < 1.0,
        "stake_1": stake_1,
        "stake_x": stake_x,
        "stake_2": stake_2,
        "retorno": retorno,
        "beneficio": beneficio,
        "roi_pct": roi_pct,
        "p_novig_1": inv_1 / suma_inv,
        "p_novig_x": inv_x / suma_inv,
        "p_novig_2": inv_2 / suma_inv,
    }


def calcular_auditoria_casa_historica(df: pd.DataFrame, equipo: str) -> dict | None:
    fuente_sel = None
    for nombre, h_col, d_col, a_col in BLOQUES_CUOTAS_1X2:
        if all(c in df.columns for c in [h_col, d_col, a_col]):
            sub_valido = df.dropna(subset=[h_col, d_col, a_col])
            sub_valido = sub_valido[(sub_valido[h_col] > 1.0) & (sub_valido[d_col] > 1.0) & (sub_valido[a_col] > 1.0)]
            if len(sub_valido) >= 5:
                fuente_sel = (nombre, h_col, d_col, a_col)
                break
    if not fuente_sel:
        return None

    nombre_fuente, h_col, d_col, a_col = fuente_sel
    eq_df = df[(df["HomeTeam"] == equipo) | (df["AwayTeam"] == equipo)].dropna(subset=[h_col, d_col, a_col]).copy()
    eq_df = eq_df[(eq_df[h_col] > 1.0) & (eq_df[d_col] > 1.0) & (eq_df[a_col] > 1.0)]
    if eq_df.empty:
        return None

    registros = []
    for _, row in eq_df.iterrows():
        ch, cd, ca = float(row[h_col]), float(row[d_col]), float(row[a_col])
        inv_h, inv_d, inv_a = 1.0 / ch, 1.0 / cd, 1.0 / ca
        suma_inv = inv_h + inv_d + inv_a
        margen_pct = (suma_inv - 1.0) * 100.0
        es_local = row["HomeTeam"] == equipo
        ftr = row["FTR"]

        if es_local:
            cuota_favor = ch
            # Cuota sintética Casa Opuesta (Doble Oportunidad X2 por dutching entre D y A)
            cuota_opuesta = (cd * ca) / (cd + ca)
            p_imp_favor = inv_h / suma_inv
            gano_favor = ftr == "H"
            mercado_op = "X2 (Contra Local)"
        else:
            cuota_favor = ca
            # Cuota sintética Casa Opuesta (Doble Oportunidad 1X por dutching entre H y D)
            cuota_opuesta = (ch * cd) / (ch + cd)
            p_imp_favor = inv_a / suma_inv
            gano_favor = ftr == "A"
            mercado_op = "1X (Contra Visita)"

        pnl_favor = (cuota_favor - 1.0) if gano_favor else -1.0
        pnl_opuesto = (cuota_opuesta - 1.0) if (not gano_favor) else -1.0

        registros.append({
            "Fecha": row["Date"].strftime("%Y-%m-%d") if pd.notna(row["Date"]) else "",
            "Partido": f"{row['HomeTeam']} vs {row['AwayTeam']}",
            "Marcador": f"{int(row['FTHG'])}-{int(row['FTAG'])}",
            "Condición": "Local" if es_local else "Visita",
            "Cuota A Favor": round(cuota_favor, 2),
            "Cuota Casa Opuesta": round(cuota_opuesta, 2),
            "Lado Opuesto": mercado_op,
            "P&L Favor (1u)": round(pnl_favor, 2),
            "P&L Opuesto (1u)": round(pnl_opuesto, 2),
            "margen_pct": margen_pct,
            "p_imp_favor": p_imp_favor,
            "gano_favor": 1 if gano_favor else 0,
        })

    det = pd.DataFrame(registros)
    n = len(det)
    return {
        "fuente": nombre_fuente,
        "partidos": n,
        "margen_medio_pct": det["margen_pct"].mean(),
        "ganados_reales": int(det["gano_favor"].sum()),
        "ganados_esperados": float(det["p_imp_favor"].sum()),
        "roi_favor_pct": (det["P&L Favor (1u)"].sum() / n) * 100.0,
        "roi_opuesto_pct": (det["P&L Opuesto (1u)"].sum() / n) * 100.0,
        "pnl_favor_total": float(det["P&L Favor (1u)"].sum()),
        "pnl_opuesto_total": float(det["P&L Opuesto (1u)"].sum()),
        "detalle_df": det.drop(columns=["margen_pct", "p_imp_favor", "gano_favor"]),
    }


def calcular_auditoria_ou_historica(df: pd.DataFrame, equipo: str) -> dict | None:
    bloque_ou = None
    for nombre, o_col, u_col in BLOQUES_CUOTAS_OU25:
        if o_col in df.columns and u_col in df.columns:
            sub = df.dropna(subset=[o_col, u_col])
            sub = sub[(sub[o_col] > 1.0) & (sub[u_col] > 1.0)]
            if len(sub) >= 5:
                bloque_ou = (nombre, o_col, u_col)
                break
    if not bloque_ou:
        return None
    nombre, o_col, u_col = bloque_ou
    eq_df = df[(df["HomeTeam"] == equipo) | (df["AwayTeam"] == equipo)].dropna(subset=[o_col, u_col]).copy()
    eq_df = eq_df[(eq_df[o_col] > 1.0) & (eq_df[u_col] > 1.0)]
    if eq_df.empty:
        return None

    total_goles = eq_df["FTHG"] + eq_df["FTAG"]
    es_over = total_goles >= 3
    pnl_over = np.where(es_over, eq_df[o_col] - 1.0, -1.0)
    pnl_under = np.where(~es_over, eq_df[u_col] - 1.0, -1.0)
    n = len(eq_df)
    return {
        "fuente": nombre,
        "partidos": n,
        "over_pct": float(es_over.mean() * 100.0),
        "roi_over_pct": float((pnl_over.sum() / n) * 100.0),
        "roi_under_pct": float((pnl_under.sum() / n) * 100.0),
    }


def generar_dictamen_local(
    local: str,
    visita: str,
    m: dict,
    ult_local: pd.DataFrame,
    ult_visita: pd.DataFrame,
    resumen_casa: str = "",
) -> str:
    matriz = m["matriz"]
    idx_top = np.unravel_index(np.argmax(matriz), matriz.shape)
    marcador_top = f"{idx_top[0]}-{idx_top[1]} ({matriz[idx_top]*100:.1f}%)"

    candidatos_principales = [
        (f"Victoria Local ({local})", m["p1"]),
        (f"Victoria Visitante ({visita})", m["p2"]),
        ("Más de 2.5 Goles (Over 2.5)", m["over25"]),
        ("Menos de 2.5 Goles (Under 2.5)", m["under25"]),
        ("Ambos Equipos Marcan (BTTS Sí)", m["btts"]),
    ]
    if max(m["p1"], m["p2"]) < 0.55:
        candidatos_principales.extend([
            (f"Doble Oportunidad 1X ({local} o Empate)", m["p1x"]),
            (f"Doble Oportunidad X2 (Empate o {visita})", m["px2"]),
        ])

    candidatos_principales.sort(key=lambda x: x[1], reverse=True)
    pick_nombre, pick_prob = candidatos_principales[0]

    respaldos = [
        (f"Doble Oportunidad 1X ({local} o Empate)", m["p1x"]),
        (f"Doble Oportunidad X2 (Empate o {visita})", m["px2"]),
        ("Más de 1.5 Goles (Over 1.5)", m["over15"]),
        ("Menos de 3.5 Goles (Under 3.5)", m["under35"]),
    ]
    respaldos_filtrados = [r for r in respaldos if r[0] != pick_nombre]
    respaldos_filtrados.sort(key=lambda x: x[1], reverse=True)
    alt_nombre, alt_prob = respaldos_filtrados[0]

    u_l = ult_local.head(5)
    u_v = ult_visita.head(5)
    goles_favor_l = np.where(u_l["HomeTeam"] == local, u_l["FTHG"], u_l["FTAG"]).mean() if len(u_l) else m["lam_l"]
    goles_favor_v = np.where(u_v["HomeTeam"] == visita, u_v["FTHG"], u_v["FTAG"]).mean() if len(u_v) else m["lam_v"]

    if pick_prob >= 0.65:
        confianza = "Alto"
    elif pick_prob >= 0.52:
        confianza = "Medio"
    else:
        confianza = "Bajo (partido de alta paridad)"

    total_lambda = m["lam_l"] + m["lam_v"]
    riesgo = (
        f"La proyección total de goles es ajustada ({total_lambda:.2f}); cualquier expulsión o gol temprano altera la distribución."
        if 2.2 <= total_lambda <= 2.8
        else f"{local} promedia {goles_favor_l:.1f} goles en sus últimos 5 juegos y {visita} {goles_favor_v:.1f}; vigilar rotaciones de alineación."
    )

    bloque_casa = f"\n5. **ANÁLISIS CASA OPUESTA & +EV:** {resumen_casa}" if resumen_casa else ""

    return (
        "> *Nota: Dictamen emitido automáticamente por el motor cuantitativo local (sin disponibilidad de Gemini en este instante).*\n\n"
        f"1. **PICK MÁS PROBABLE (Veredicto Principal):** **{pick_nombre}** — Probabilidad matemática: **{pick_prob*100:.1f}%** | Cuota mínima rentable (Fair Odds): **{formato_cuota(pick_prob)}**.\n"
        f"2. **ALTERNATIVA CONSERVADORA:** **{alt_nombre}** — Probabilidad: **{alt_prob*100:.1f}%** | Cuota mínima rentable: **{formato_cuota(alt_prob)}**.\n"
        f"3. **MARCADOR EXACTO PROYECTADO Y NIVEL DE CONFIANZA:** **{marcador_top}** | Nivel de confianza: **{confianza}**.\n"
        f"4. **JUSTIFICACIÓN Y RIESGO CLAVE:** Con fuerzas esperadas de **{m['lam_l']:.2f} goles** para {local} y **{m['lam_v']:.2f} goles** para {visita}, el modelo concentra la mayor masa de probabilidad en este escenario. **Riesgo:** {riesgo}"
        f"{bloque_casa}"
    )


def mapear_equipo(nombre_api: str, equipos_csv: list[str]) -> str | None:
    if not nombre_api or not equipos_csv:
        return None
    clave = normalizar_texto(nombre_api)
    if clave in ALIASES_EQUIPOS and ALIASES_EQUIPOS[clave] in equipos_csv:
        return ALIASES_EQUIPOS[clave]

    mapa_norm = {normalizar_texto(eq): eq for eq in equipos_csv}
    if clave in mapa_norm:
        return mapa_norm[clave]

    for norm_eq, orig_eq in mapa_norm.items():
        if norm_eq in clave or clave in norm_eq:
            return orig_eq

    coincidencias = difflib.get_close_matches(clave, list(mapa_norm.keys()), n=1, cutoff=0.5)
    return mapa_norm[coincidencias[0]] if coincidencias else None


@st.cache_data(ttl=900)
def cargar_partidos_fecha(espn_slug: str, fecha_yyyymmdd: str) -> list[dict]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{espn_slug}/scoreboard?dates={fecha_yyyymmdd}"
    partidos = []
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        for ev in data.get("events", []):
            comp = ev.get("competitions", [{}])[0]
            competidores = comp.get("competitors", [])
            local_raw, visita_raw = "", ""
            for c in competidores:
                nombre = c.get("team", {}).get("displayName", "")
                if c.get("homeAway") == "home":
                    local_raw = nombre
                elif c.get("homeAway") == "away":
                    visita_raw = nombre

            fecha_iso = ev.get("date", "")
            hora_local_str = ""
            if fecha_iso:
                try:
                    dt_utc = datetime.fromisoformat(fecha_iso.replace("Z", "+00:00"))
                    dt_loc = dt_utc.astimezone(ZONA_HORARIA_LOCAL)
                    hora_local_str = dt_loc.strftime("%I:%M %p")
                except Exception:
                    hora_local_str = fecha_iso

            estado = ev.get("status", {}).get("type", {}).get("shortDetail", "")
            if local_raw and visita_raw:
                partidos.append({
                    "local_api": local_raw,
                    "visita_api": visita_raw,
                    "hora": hora_local_str,
                    "estado": estado,
                })
    except Exception:
        return []
    return partidos


@st.cache_data(ttl=3600)
def cargar_datos_historicos(
    tipo_fuente: str,
    codigo_liga: str,
    codigos_temp: list[str],
    nombres_temp: list[str],
) -> pd.DataFrame:
    if tipo_fuente == "eu":
        frames = []
        for temp in codigos_temp:
            url = f"https://www.football-data.co.uk/mmz4281/{temp}/{codigo_liga}.csv"
            try:
                df = pd.read_csv(url, encoding="latin1")
                df["Temporada"] = f"20{temp[:2]}/20{temp[2:]}"
                frames.append(df)
            except Exception:
                continue
        if not frames:
            return pd.DataFrame()
        data = pd.concat(frames, ignore_index=True)
    else:
        url = f"https://www.football-data.co.uk/new/{codigo_liga}.csv"
        try:
            data = pd.read_csv(url, encoding="latin1")
        except Exception:
            return pd.DataFrame()

        renombres = {
            "Home": "HomeTeam",
            "Away": "AwayTeam",
            "HG": "FTHG",
            "AG": "FTAG",
            "Res": "FTR",
            "Season": "Temporada",
        }
        data = data.rename(columns=renombres)
        if "Temporada" in data.columns:
            data["Temporada"] = data["Temporada"].fillna("").astype(str)
            anios_sel = set()
            for nt in nombres_temp:
                for parte in nt.split("/"):
                    anios_sel.add(parte.strip())
            filtrado = data[data["Temporada"].apply(lambda s: any(a in s for a in anios_sel))]
            if not filtrado.empty:
                data = filtrado
            else:
                ultimas_temps = sorted(data["Temporada"].dropna().unique())[-2:]
                data = data[data["Temporada"].isin(ultimas_temps)]

    cols_base = [
        "Temporada", "Date", "HomeTeam", "AwayTeam",
        "FTHG", "FTAG", "FTR", "HS", "AS", "HST", "AST", "HC", "AC",
    ]
    cols_cuotas = [
        "AvgH", "AvgD", "AvgA", "B365H", "B365D", "B365A", "PSH", "PSD", "PSA",
        "AvgCH", "AvgCD", "AvgCA", "B365CH", "B365CD", "B365CA", "PSCH", "PSCD", "PSCA",
        "Avg>2.5", "Avg<2.5", "B365>2.5", "B365<2.5",
    ]
    cols_disponibles = [c for c in cols_base + cols_cuotas if c in data.columns]
    data = data[cols_disponibles].copy()
    data["FTHG"] = pd.to_numeric(data["FTHG"], errors="coerce")
    data["FTAG"] = pd.to_numeric(data["FTAG"], errors="coerce")
    for c in cols_cuotas:
        if c in data.columns:
            data[c] = pd.to_numeric(data[c], errors="coerce")

    data = data.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])

    ftr_calculado = np.where(
        data["FTHG"] > data["FTAG"],
        "H",
        np.where(data["FTHG"] < data["FTAG"], "A", "D"),
    )
    if "FTR" not in data.columns:
        data["FTR"] = ftr_calculado
    else:
        ftr_actual = data["FTR"].fillna("").astype(str).str.strip().str.upper()
        es_valido = ftr_actual.isin(["H", "D", "A"]).to_numpy(dtype=bool, na_value=False)
        data["FTR"] = np.where(es_valido, ftr_actual.to_numpy(dtype=object), ftr_calculado)

    data["Date"] = pd.to_datetime(data["Date"], dayfirst=True, errors="coerce")
    return data.sort_values("Date", ascending=False)


def calcular_metricas_poisson(df: pd.DataFrame, local: str, visita: str):
    media_goles_local = df["FTHG"].mean()
    media_goles_visita = df["FTAG"].mean()

    df_local = df[df["HomeTeam"] == local]
    df_visita = df[df["AwayTeam"] == visita]

    ataque_local = (df_local["FTHG"].mean() / media_goles_local) if len(df_local) else 1.0
    defensa_local = (df_local["FTAG"].mean() / media_goles_visita) if len(df_local) else 1.0

    ataque_visita = (df_visita["FTAG"].mean() / media_goles_visita) if len(df_visita) else 1.0
    defensa_visita = (df_visita["FTHG"].mean() / media_goles_local) if len(df_visita) else 1.0

    lambda_local = ataque_local * defensa_visita * media_goles_local
    lambda_visita = ataque_visita * defensa_local * media_goles_visita

    max_goles = 7
    matriz = np.outer(
        [poisson_pmf(i, lambda_local) for i in range(max_goles)],
        [poisson_pmf(j, lambda_visita) for j in range(max_goles)],
    )
    prob_1 = np.tril(matriz, -1).sum()
    prob_x = np.trace(matriz)
    prob_2 = np.triu(matriz, 1).sum()
    prob_btts = matriz[1:, 1:].sum()
    prob_over15 = sum(
        matriz[i, j] for i in range(max_goles) for j in range(max_goles) if (i + j) >= 2
    )
    prob_over25 = sum(
        matriz[i, j] for i in range(max_goles) for j in range(max_goles) if (i + j) >= 3
    )
    prob_under35 = sum(
        matriz[i, j] for i in range(max_goles) for j in range(max_goles) if (i + j) <= 3
    )
    prob_under25 = 1.0 - prob_over25
    prob_1x = prob_1 + prob_x
    prob_x2 = prob_x + prob_2

    return {
        "lam_l": lambda_local,
        "lam_v": lambda_visita,
        "p1": prob_1,
        "px": prob_x,
        "p2": prob_2,
        "p1x": prob_1x,
        "px2": prob_x2,
        "btts": prob_btts,
        "btts_no": 1.0 - prob_btts,
        "over15": prob_over15,
        "over25": prob_over25,
        "under25": prob_under25,
        "under35": prob_under35,
        "matriz": matriz,
    }


def construir_contexto_ia(
    liga: str,
    temps: list[str],
    local: str,
    visita: str,
    m: dict,
    h2h_df: pd.DataFrame,
    ult_local: pd.DataFrame,
    ult_visita: pd.DataFrame,
    contexto_casa_opuesta: str = "",
) -> str:
    matriz = m["matriz"]
    indices_top = np.dstack(np.unravel_index(np.argsort(matriz.ravel())[::-1][:3], matriz.shape))[0]
    top_marcadores = ", ".join([f"{i}-{j} ({matriz[i, j]*100:.1f}%)" for i, j in indices_top])

    resumen_h2h = (
        h2h_df[["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]].head(5).to_string(index=False)
        if not h2h_df.empty
        else "Sin enfrentamientos directos en las temporadas seleccionadas."
    )
    resumen_l = ult_local[["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]].head(5).to_string(index=False)
    resumen_v = ult_visita[["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]].head(5).to_string(index=False)

    bloque_casa = f"\nAnálisis de Casa Opuesta, Cuotas, +EV y Arbitraje:\n{contexto_casa_opuesta}\n" if contexto_casa_opuesta else ""

    return f"""
Actúa como un analista cuantitativo de fútbol experto en modelos de Poisson, probabilidad implícita, arbitraje entre casas (surebets/coberturas) y gestión de riesgo.
Tu objetivo es emitir un DICTAMEN ESTADÍSTICO DECISIVO sobre el escenario más probable del partido, respaldado estrictamente por estos números:

- Competición: {liga} | Temporadas: {', '.join(temps)}
- Partido: {local} (Local) vs {visita} (Visitante)
- Goles Esperados (Lambda): {local} = {m['lam_l']:.2f} | {visita} = {m['lam_v']:.2f} (Total esperado: {m['lam_l'] + m['lam_v']:.2f})
- Probabilidades 1X2 y Cuota Justa:
  * Local ({local}): {m['p1']*100:.1f}% (Cuota justa: {formato_cuota(m['p1'])})
  * Empate: {m['px']*100:.1f}% (Cuota justa: {formato_cuota(m['px'])})
  * Visitante ({visita}): {m['p2']*100:.1f}% (Cuota justa: {formato_cuota(m['p2'])})
- Doble Oportunidad:
  * 1X: {m['p1x']*100:.1f}% (Cuota justa: {formato_cuota(m['p1x'])})
  * X2: {m['px2']*100:.1f}% (Cuota justa: {formato_cuota(m['px2'])})
- Mercados de Goles:
  * Over 1.5: {m['over15']*100:.1f}% (Cuota justa: {formato_cuota(m['over15'])})
  * Over 2.5: {m['over25']*100:.1f}% (Cuota justa: {formato_cuota(m['over25'])})
  * Under 2.5: {m['under25']*100:.1f}% (Cuota justa: {formato_cuota(m['under25'])})
  * Ambos Marcan (BTTS Sí): {m['btts']*100:.1f}% (Cuota justa: {formato_cuota(m['btts'])})
- Top 3 Marcadores Exactos: {top_marcadores}
{bloque_casa}
Últimos 5 partidos de {local}:
{resumen_l}

Últimos 5 partidos de {visita}:
{resumen_v}

Historial Directo (H2H):
{resumen_h2h}
"""


st.title("Panel de Análisis Histórico, Casa Opuesta & Dictamen IA")

hoy_local = datetime.now(ZONA_HORARIA_LOCAL).date()

with st.sidebar:
    st.header("1. Jornada y Competición")
    fecha_sel = st.date_input("Fecha de partidos", value=hoy_local)
    liga_nombre = st.selectbox("Competición (19 ligas)", list(LIGAS.keys()))
    temps_sel = st.multiselect(
        "Temporadas históricas",
        list(TEMPORADAS.keys()),
        default=["2026/2027", "2025/2026"],
    )

    st.divider()
    st.header("2. Configuración del Asistente IA")
    api_key_secret = ""
    try:
        if "GEMINI_API_KEY" in st.secrets and st.secrets["GEMINI_API_KEY"]:
            api_key_secret = st.secrets["GEMINI_API_KEY"]
    except Exception:
        api_key_secret = ""

    if api_key_secret:
        api_key_input = api_key_secret
        st.success("Gemini API conectada")
    else:
        api_key_input = st.text_input(
            "Gemini API Key",
            type="password",
            help="Guárdala en Streamlit Secrets como GEMINI_API_KEY.",
        )
    modelo_gemini_sel = st.text_input("Modelo Gemini", value=MODELO_GEMINI_DEFAULT)

if not temps_sel:
    st.warning("Selecciona al menos una temporada histórica en el panel lateral.")
    st.stop()

cfg_liga = LIGAS[liga_nombre]
df_hist = cargar_datos_historicos(
    cfg_liga["tipo"],
    cfg_liga["csv"],
    [TEMPORADAS[t] for t in temps_sel],
    temps_sel,
)

if df_hist.empty:
    st.error("No se pudieron recuperar datos históricos para esta liga o temporada.")
    st.stop()

equipos = sorted(df_hist["HomeTeam"].unique())
partidos_hoy = cargar_partidos_fecha(cfg_liga["espn"], fecha_sel.strftime("%Y%m%d"))

st.subheader(f"Cartelera detectada ({fecha_sel.strftime('%d/%m/%Y')}) — {liga_nombre}")

idx_local_default = 0
idx_visita_default = min(1, len(equipos) - 1)

if partidos_hoy:
    opciones_jornada = ["Selección manual de equipos"] + [
        f"{p['hora']} | {p['local_api']} vs {p['visita_api']} ({p['estado']})"
        for p in partidos_hoy
    ]
    partido_elegido = st.selectbox(
        "Selecciona un partido programado para cargar su análisis automáticamente:",
        opciones_jornada,
        index=1,
    )
    if partido_elegido != "Selección manual de equipos":
        pos = opciones_jornada.index(partido_elegido) - 1
        elegido = partidos_hoy[pos]
        loc_mapeado = mapear_equipo(elegido["local_api"], equipos)
        vis_mapeado = mapear_equipo(elegido["visita_api"], equipos)
        if loc_mapeado in equipos:
            idx_local_default = equipos.index(loc_mapeado)
        if vis_mapeado in equipos:
            idx_visita_default = equipos.index(vis_mapeado)
else:
    st.info(
        f"No hay partidos programados de {liga_nombre} para el {fecha_sel.strftime('%d/%m/%Y')}. "
        "Puedes elegir cualquier cruce manualmente abajo."
    )

col1, col2 = st.columns(2)
equipo_local = col1.selectbox("Equipo Local", equipos, index=idx_local_default)
equipo_visita = col2.selectbox("Equipo Visitante", equipos, index=idx_visita_default)

partido_id = f"{liga_nombre}_{equipo_local}_{equipo_visita}_{'_'.join(temps_sel)}"
metricas = calcular_metricas_poisson(df_hist, equipo_local, equipo_visita)
matriz_prob = metricas["matriz"]

m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric("λ Goles Local", f"{metricas['lam_l']:.2f}")
m2.metric("λ Goles Visita", f"{metricas['lam_v']:.2f}")
m3.metric("Local (1)", f"{metricas['p1']*100:.1f}%")
m4.metric("Empate (X)", f"{metricas['px']*100:.1f}%")
m5.metric("Visita (2)", f"{metricas['p2']*100:.1f}%")
m6.metric("Over 2.5", f"{metricas['over25']*100:.1f}%")

h2h = df_hist[
    ((df_hist["HomeTeam"] == equipo_local) & (df_hist["AwayTeam"] == equipo_visita))
    | ((df_hist["HomeTeam"] == equipo_visita) & (df_hist["AwayTeam"] == equipo_local))
]
ultimos_local = df_hist[(df_hist["HomeTeam"] == equipo_local) | (df_hist["AwayTeam"] == equipo_local)].head(15).copy()
ultimos_visita = df_hist[(df_hist["HomeTeam"] == equipo_visita) | (df_hist["AwayTeam"] == equipo_visita)].head(15).copy()

tab_ia, tab_casa, tab_matriz, tab_h2h, tab_tend = st.tabs([
    "Dictamen Analítico IA",
    "Casa Opuesta & +EV",
    "Matriz de Marcadores",
    "Historial Directo (H2H)",
    "Tendencia de Goles",
])

lineas_contexto_casa = []

with tab_casa:
    st.subheader(f"Análisis Casa Opuesta, Coberturas y Valor Esperado (+EV): {equipo_local} vs {equipo_visita}")

    # --- A. COMPARADOR CASA A VS CASA OPUESTA (ARBITRAJE / COBERTURA) ---
    st.markdown("### 1. Comparador Casa Principal vs. Casa Opuesta (Surebet / Cobertura)")
    tipo_par = st.selectbox(
        "Selecciona el cruce de mercados opuestos",
        [
            f"Local ({equipo_local}) vs Casa Opuesta X2",
            f"Visita ({equipo_visita}) vs Casa Opuesta 1X",
            "Over 2.5 vs Casa Opuesta Under 2.5",
            "Ambos Marcan (Sí) vs Casa Opuesta (No)",
            "3 vías: 1 vs X vs 2 (3 casas)",
        ],
        key=f"par_{partido_id}",
    )
    inversion_total = st.number_input(
        "Inversión total a repartir ($)",
        min_value=1.0,
        value=100.0,
        step=10.0,
        key=f"inv_{partido_id}",
    )

    if tipo_par.startswith("3 vías"):
        c1, cx, c2 = st.columns(3)
        cu_1 = c1.number_input(
            f"Casa 1: Local (Justa {formato_cuota(metricas['p1'])})",
            min_value=0.0, value=0.0, step=0.05, key=f"arb3_1_{partido_id}",
        )
        cu_x = cx.number_input(
            f"Casa 2: Empate (Justa {formato_cuota(metricas['px'])})",
            min_value=0.0, value=0.0, step=0.05, key=f"arb3_x_{partido_id}",
        )
        cu_2 = c2.number_input(
            f"Casa 3: Visita (Justa {formato_cuota(metricas['p2'])})",
            min_value=0.0, value=0.0, step=0.05, key=f"arb3_2_{partido_id}",
        )
        res_arb = calcular_casa_opuesta_3vias(cu_1, cu_x, cu_2, inversion_total)
        if res_arb:
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Margen Combinado", f"{res_arb['margen_pct']:+.2f}%")
            k2.metric("Retorno Equilibrado", f"${res_arb['retorno']:.2f}")
            k3.metric("Ganancia / Pérdida", f"${res_arb['beneficio']:+.2f}")
            k4.metric("ROI Cobertura", f"{res_arb['roi_pct']:+.2f}%")
            if res_arb["es_surebet"]:
                st.success(f"ARBITRAJE (Surebet) detectado: apuesta ${res_arb['stake_1']:.2f} a 1, ${res_arb['stake_x']:.2f} a X y ${res_arb['stake_2']:.2f} a 2.")
            else:
                st.info(f"Sin arbitraje (margen {res_arb['margen_pct']:.2f}%). Reparto para equilibrar pérdidas/cobertura: ${res_arb['stake_1']:.2f} (1) | ${res_arb['stake_x']:.2f} (X) | ${res_arb['stake_2']:.2f} (2).")
            lineas_contexto_casa.append(
                f"Cobertura 3 vías (1={cu_1:.2f}, X={cu_x:.2f}, 2={cu_2:.2f}): margen {res_arb['margen_pct']:+.2f}%, ROI {res_arb['roi_pct']:+.2f}%."
            )
    else:
        if tipo_par.startswith("Local"):
            lbl_a, lbl_b = f"Casa A: Local ({equipo_local})", "Casa Opuesta: X2"
            p_a, p_b = metricas["p1"], metricas["px2"]
        elif tipo_par.startswith("Visita"):
            lbl_a, lbl_b = f"Casa A: Visita ({equipo_visita})", "Casa Opuesta: 1X"
            p_a, p_b = metricas["p2"], metricas["p1x"]
        elif tipo_par.startswith("Over"):
            lbl_a, lbl_b = "Casa A: Over 2.5", "Casa Opuesta: Under 2.5"
            p_a, p_b = metricas["over25"], metricas["under25"]
        else:
            lbl_a, lbl_b = "Casa A: BTTS Sí", "Casa Opuesta: BTTS No"
            p_a, p_b = metricas["btts"], metricas["btts_no"]

        ca, cb = st.columns(2)
        cu_a = ca.number_input(
            f"{lbl_a} (Justa {formato_cuota(p_a)})",
            min_value=0.0, value=0.0, step=0.05, key=f"arb2_a_{partido_id}_{tipo_par}",
        )
        cu_b = cb.number_input(
            f"{lbl_b} (Justa {formato_cuota(p_b)})",
            min_value=0.0, value=0.0, step=0.05, key=f"arb2_b_{partido_id}_{tipo_par}",
        )
        res_arb = calcular_casa_opuesta_2vias(cu_a, cu_b, inversion_total)
        if res_arb:
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Margen Combinado", f"{res_arb['margen_pct']:+.2f}%")
            k2.metric(f"Apostar {lbl_a.split(': ')[1]}", f"${res_arb['stake_a']:.2f}")
            k3.metric(f"Apostar {lbl_b.split(': ')[1]}", f"${res_arb['stake_b']:.2f}")
            k4.metric("Ganancia / ROI", f"${res_arb['beneficio']:+.2f} ({res_arb['roi_pct']:+.2f}%)")
            if res_arb["es_surebet"]:
                st.success(f"ARBITRAJE (Surebet) detectado: retorno garantizado de ${res_arb['retorno']:.2f} sin importar el resultado.")
            else:
                st.info(f"Sin arbitraje (margen {res_arb['margen_pct']:.2f}%). Prob. sin vig del mercado: {res_arb['p_novig_a']*100:.1f}% vs {res_arb['p_novig_b']*100:.1f}%.")

            ev_a = calcular_ev_y_kelly(p_a, cu_a)
            ev_b = calcular_ev_y_kelly(p_b, cu_b)
            if ev_a["ev_pct"] > 0 and ev_a["ev_pct"] >= ev_b["ev_pct"]:
                st.success(f"Mayor ventaja matemática: **{lbl_a}** (+EV {ev_a['ev_pct']:+.1f}% vs. {ev_b['ev_pct']:+.1f}% en la opuesta).")
            elif ev_b["ev_pct"] > 0:
                st.success(f"FADE / Lado Opuesto con valor: **{lbl_b}** (+EV {ev_b['ev_pct']:+.1f}% vs. {ev_a['ev_pct']:+.1f}% en Casa A).")
            lineas_contexto_casa.append(
                f"Cruce {lbl_a} ({cu_a:.2f}, EV {ev_a['ev_pct']:+.1f}%) vs {lbl_b} ({cu_b:.2f}, EV {ev_b['ev_pct']:+.1f}%): "
                f"margen {res_arb['margen_pct']:+.2f}%, ROI cobertura {res_arb['roi_pct']:+.2f}%, surebet={'SÍ' if res_arb['es_surebet'] else 'NO'}."
            )

    st.divider()

    # --- B. CALCULADORA +EV Y CRITERIO DE KELLY ---
    st.markdown("### 2. Escáner de Cuotas de Tu Casa (+EV & Criterio de Kelly)")
    fraccion_kelly = st.selectbox(
        "Perfil de riesgo (Fracción de Kelly)",
        [0.25, 0.50, 1.00],
        index=0,
        format_func=lambda x: {
            0.25: "Cuarto Kelly (25% - Conservador)",
            0.50: "Medio Kelly (50% - Balanceado)",
            1.00: "Kelly Completo (100% - Agresivo)",
        }[x],
        key=f"kelly_{partido_id}",
    )

    c_o1, c_o2, c_o3, c_o4, c_o5, c_o6 = st.columns(6)
    in_c1 = c_o1.number_input("Cuota 1", min_value=0.0, value=0.0, step=0.05, key=f"ev_1_{partido_id}")
    in_cx = c_o2.number_input("Cuota X", min_value=0.0, value=0.0, step=0.05, key=f"ev_x_{partido_id}")
    in_c2 = c_o3.number_input("Cuota 2", min_value=0.0, value=0.0, step=0.05, key=f"ev_2_{partido_id}")
    in_co = c_o4.number_input("Over 2.5", min_value=0.0, value=0.0, step=0.05, key=f"ev_o_{partido_id}")
    in_cu = c_o5.number_input("Under 2.5", min_value=0.0, value=0.0, step=0.05, key=f"ev_u_{partido_id}")
    in_cb = c_o6.number_input("BTTS Sí", min_value=0.0, value=0.0, step=0.05, key=f"ev_b_{partido_id}")

    mercados_ev = [
        (f"Local ({equipo_local})", metricas["p1"], in_c1),
        ("Empate (X)", metricas["px"], in_cx),
        (f"Visita ({equipo_visita})", metricas["p2"], in_c2),
        ("Over 2.5", metricas["over25"], in_co),
        ("Under 2.5", metricas["under25"], in_cu),
        ("BTTS Sí", metricas["btts"], in_cb),
    ]

    filas_ev = []
    for nombre_m, prob_m, cuota_in in mercados_ev:
        r = calcular_ev_y_kelly(prob_m, cuota_in, fraccion_kelly)
        if not r["valido"]:
            veredicto = "Pendiente cuota"
        elif r["ev_pct"] >= 3.0:
            veredicto = "VALOR ALTO (+EV)"
        elif r["ev_pct"] > 0.0:
            veredicto = "Valor leve (+EV)"
        else:
            veredicto = "Sin valor (revisar opuesta)"

        filas_ev.append({
            "Mercado": nombre_m,
            "Prob. Poisson": f"{prob_m*100:.1f}%",
            "Cuota Justa": formato_cuota(prob_m),
            "Cuota Casa": f"{cuota_in:.2f}" if cuota_in > 1.0 else "—",
            "Edge (%)": f"{r['edge_pct']:+.1f}%" if r["valido"] else "—",
            "EV (%)": f"{r['ev_pct']:+.1f}%" if r["valido"] else "—",
            "Kelly Sug.": f"{r['kelly_pct']:.2f}%" if r["valido"] else "—",
            "Diagnóstico": veredicto,
        })
        if r["valido"]:
            lineas_contexto_casa.append(
                f"{nombre_m}: cuota casa {cuota_in:.2f} vs justa {formato_cuota(prob_m)}, EV {r['ev_pct']:+.1f}%, Kelly {r['kelly_pct']:.2f}%."
            )

    st.dataframe(pd.DataFrame(filas_ev), use_container_width=True, hide_index=True)

    st.divider()

    # --- C. AUDITORÍA HISTÓRICA DE LA CASA (A FAVOR VS CASA OPUESTA) ---
    st.markdown("### 3. Auditoría Histórica de Cuotas de Cierre (A Favor vs. Casa Opuesta)")
    st.caption(
        "Compara en las temporadas seleccionadas el rendimiento real (stake plano 1u) de apostar a favor de cada equipo "
        "contra apostar siempre al lado opuesto (doble oportunidad contraria sintética por dutching)."
    )

    aud_l = calcular_auditoria_casa_historica(df_hist, equipo_local)
    aud_v = calcular_auditoria_casa_historica(df_hist, equipo_visita)
    ou_l = calcular_auditoria_ou_historica(df_hist, equipo_local)
    ou_v = calcular_auditoria_ou_historica(df_hist, equipo_visita)

    if aud_l or aud_v:
        col_al, col_av = st.columns(2)
        if aud_l:
            with col_al:
                st.markdown(f"**{equipo_local}** — Fuente: `{aud_l['fuente']}` ({aud_l['partidos']} partidos)")
                a1, a2, a3 = st.columns(3)
                a1.metric("Margen Medio Casa", f"{aud_l['margen_medio_pct']:.2f}%")
                a2.metric("ROI A Favor", f"{aud_l['roi_favor_pct']:+.1f}%")
                a3.metric("ROI Casa Opuesta", f"{aud_l['roi_opuesto_pct']:+.1f}%")
                st.caption(
                    f"Victorias reales: **{aud_l['ganados_reales']}** vs. esperadas por la casa: **{aud_l['ganados_esperados']:.1f}**"
                    + (f" | Over 2.5 real: **{ou_l['over_pct']:.1f}%** (ROI Over {ou_l['roi_over_pct']:+.1f}% / Under {ou_l['roi_under_pct']:+.1f}%)" if ou_l else "")
                )
                lineas_contexto_casa.append(
                    f"Histórico {equipo_local} ({aud_l['fuente']}, {aud_l['partidos']} juegos): victorias reales {aud_l['ganados_reales']} vs esp. {aud_l['ganados_esperados']:.1f}, "
                    f"ROI favor {aud_l['roi_favor_pct']:+.1f}%, ROI opuesto {aud_l['roi_opuesto_pct']:+.1f}%."
                )
                with st.expander(f"Ver últimos registros de cuotas de {equipo_local}"):
                    st.dataframe(aud_l["detalle_df"].head(12), use_container_width=True, hide_index=True)

        if aud_v:
            with col_av:
                st.markdown(f"**{equipo_visita}** — Fuente: `{aud_v['fuente']}` ({aud_v['partidos']} partidos)")
                b1, b2, b3 = st.columns(3)
                b1.metric("Margen Medio Casa", f"{aud_v['margen_medio_pct']:.2f}%")
                b2.metric("ROI A Favor", f"{aud_v['roi_favor_pct']:+.1f}%")
                b3.metric("ROI Casa Opuesta", f"{aud_v['roi_opuesto_pct']:+.1f}%")
                st.caption(
                    f"Victorias reales: **{aud_v['ganados_reales']}** vs. esperadas por la casa: **{aud_v['ganados_esperados']:.1f}**"
                    + (f" | Over 2.5 real: **{ou_v['over_pct']:.1f}%** (ROI Over {ou_v['roi_over_pct']:+.1f}% / Under {ou_v['roi_under_pct']:+.1f}%)" if ou_v else "")
                )
                lineas_contexto_casa.append(
                    f"Histórico {equipo_visita} ({aud_v['fuente']}, {aud_v['partidos']} juegos): victorias reales {aud_v['ganados_reales']} vs esp. {aud_v['ganados_esperados']:.1f}, "
                    f"ROI favor {aud_v['roi_favor_pct']:+.1f}%, ROI opuesto {aud_v['roi_opuesto_pct']:+.1f}%."
                )
                with st.expander(f"Ver últimos registros de cuotas de {equipo_visita}"):
                    st.dataframe(aud_v["detalle_df"].head(12), use_container_width=True, hide_index=True)

        datos_roi = []
        if aud_l:
            datos_roi.extend([
                {"Equipo": equipo_local, "Estrategia": "A Favor", "ROI (%)": aud_l["roi_favor_pct"]},
                {"Equipo": equipo_local, "Estrategia": "Casa Opuesta (Contra)", "ROI (%)": aud_l["roi_opuesto_pct"]},
            ])
        if aud_v:
            datos_roi.extend([
                {"Equipo": equipo_visita, "Estrategia": "A Favor", "ROI (%)": aud_v["roi_favor_pct"]},
                {"Equipo": equipo_visita, "Estrategia": "Casa Opuesta (Contra)", "ROI (%)": aud_v["roi_opuesto_pct"]},
            ])
        fig_roi = px.bar(
            pd.DataFrame(datos_roi),
            x="Equipo",
            y="ROI (%)",
            color="Estrategia",
            barmode="group",
            title="Rentabilidad Histórica (ROI %): Apostar A Favor vs. Casa Opuesta",
        )
        st.plotly_chart(fig_roi, use_container_width=True)
    else:
        st.info("Los archivos CSV descargados para esta liga y temporada no incluyen columnas históricas de cuotas 1X2.")

resumen_casa_texto = "\n".join(lineas_contexto_casa)

with tab_ia:
    st.subheader(f"Dictamen Estadístico: {equipo_local} vs {equipo_visita}")

    if st.session_state.get("partido_actual") != partido_id:
        st.session_state["partido_actual"] = partido_id
        st.session_state["mensajes_ia"] = []

    contexto_sistema = construir_contexto_ia(
        liga_nombre, temps_sel, equipo_local, equipo_visita,
        metricas, h2h, ultimos_local, ultimos_visita,
        contexto_casa_opuesta=resumen_casa_texto,
    )

    if st.button("Emitir Dictamen Más Probable", type="primary"):
        prompt_dictamen = (
            "Emite un DICTAMEN FINAL estructurado y directo con este formato exacto:\n"
            "1. **PICK MÁS PROBABLE (Veredicto Principal):** Indica el mercado con mayor respaldo matemático "
            "(1X2, Doble Oportunidad, Over/Under 2.5 o BTTS), su probabilidad %, y la cuota mínima rentable para entrar.\n"
            "2. **ALTERNATIVA CONSERVADORA:** Una jugada de respaldo de menor varianza.\n"
            "3. **MARCADOR EXACTO PROYECTADO Y NIVEL DE CONFIANZA:** (Bajo / Medio / Alto) según coherencia entre Poisson y racha de últimos 5 partidos.\n"
            "4. **JUSTIFICACIÓN Y RIESGO CLAVE:** Explica brevemente por qué los números favorecen este dictamen y qué factor podría invalidarlo.\n"
            "5. **LECTURA CASA OPUESTA / +EV:** Si se cargaron cuotas o hay historial de cuotas de cierre, indica si conviene ir a favor, al lado opuesto (fade/cobertura) o abstenerse."
        )
        with st.spinner("Calculando veredicto estadístico más probable..."):
            if not api_key_input:
                respuesta = generar_dictamen_local(
                    equipo_local, equipo_visita, metricas, ultimos_local, ultimos_visita, resumen_casa_texto
                )
                st.session_state["mensajes_ia"] = [{"role": "assistant", "content": respuesta}]
            else:
                client = genai.Client(api_key=api_key_input)
                try:
                    respuesta = consultar_gemini(
                        client,
                        modelo_gemini_sel,
                        f"{contexto_sistema}\n\nInstrucción:\n{prompt_dictamen}",
                    )
                    st.session_state["mensajes_ia"] = [{"role": "assistant", "content": respuesta}]
                except Exception as e:
                    if any(cod in str(e) for cod in ["503", "UNAVAILABLE", "429", "404"]):
                        respuesta_local = generar_dictamen_local(
                            equipo_local, equipo_visita, metricas, ultimos_local, ultimos_visita, resumen_casa_texto
                        )
                        st.session_state["mensajes_ia"] = [{"role": "assistant", "content": respuesta_local}]
                    else:
                        st.error(f"Error al consultar Gemini: {e}")

    for msg in st.session_state["mensajes_ia"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    pregunta = st.chat_input("Pregunta por una cuota o cobertura (ej: 'Casa A paga 2.10 al local y Opuesta 1.85 al X2')...")
    if pregunta:
        st.session_state["mensajes_ia"].append({"role": "user", "content": pregunta})
        with st.chat_message("user"):
            st.markdown(pregunta)

        with st.chat_message("assistant"):
            with st.spinner("Evaluando consulta..."):
                if not api_key_input:
                    respuesta = generar_dictamen_local(
                        equipo_local, equipo_visita, metricas, ultimos_local, ultimos_visita, resumen_casa_texto
                    )
                    st.markdown(respuesta)
                    st.session_state["mensajes_ia"].append({"role": "assistant", "content": respuesta})
                else:
                    client = genai.Client(api_key=api_key_input)
                    try:
                        historial_chat = "\n".join(
                            [f"{m['role'].upper()}: {m['content']}" for m in st.session_state["mensajes_ia"]]
                        )
                        respuesta = consultar_gemini(
                            client,
                            modelo_gemini_sel,
                            f"{contexto_sistema}\n\nConversación previa:\n{historial_chat}",
                        )
                        st.markdown(respuesta)
                        st.session_state["mensajes_ia"].append({"role": "assistant", "content": respuesta})
                    except Exception as e:
                        if any(cod in str(e) for cod in ["503", "UNAVAILABLE", "429", "404"]):
                            tabla_ev = (
                                "> *Servidores de Gemini no disponibles en este momento. Cuotas mínimas rentables (Fair Odds) para comparar contra tu casa o cobertura opuesta:*\n\n"
                                f"- **Local ({equipo_local}):** {metricas['p1']*100:.1f}% → Cuota justa **{formato_cuota(metricas['p1'])}**\n"
                                f"- **Empate (X):** {metricas['px']*100:.1f}% → Cuota justa **{formato_cuota(metricas['px'])}**\n"
                                f"- **Visita ({equipo_visita}):** {metricas['p2']*100:.1f}% → Cuota justa **{formato_cuota(metricas['p2'])}**\n"
                                f"- **Doble Oportunidad 1X:** {metricas['p1x']*100:.1f}% → Cuota justa **{formato_cuota(metricas['p1x'])}**\n"
                                f"- **Doble Oportunidad X2:** {metricas['px2']*100:.1f}% → Cuota justa **{formato_cuota(metricas['px2'])}**\n"
                                f"- **Over 2.5 Goles:** {metricas['over25']*100:.1f}% → Cuota justa **{formato_cuota(metricas['over25'])}**\n"
                                f"- **Under 2.5 Goles:** {metricas['under25']*100:.1f}% → Cuota justa **{formato_cuota(metricas['under25'])}**\n"
                                f"- **Ambos Marcan (BTTS Sí):** {metricas['btts']*100:.1f}% → Cuota justa **{formato_cuota(metricas['btts'])}**"
                            )
                            st.markdown(tabla_ev)
                            st.session_state["mensajes_ia"].append({"role": "assistant", "content": tabla_ev})
                        else:
                            st.error(f"Error al consultar Gemini: {e}")

with tab_matriz:
    fig_heat = go.Figure(
        data=go.Heatmap(
            z=matriz_prob * 100,
            x=[f"Visita {i}" for i in range(7)],
            y=[f"Local {i}" for i in range(7)],
            text=np.round(matriz_prob * 100, 1),
            texttemplate="%{text}%",
            colorscale="Blues",
        )
    )
    fig_heat.update_layout(title="Probabilidad de Marcador Exacto (%)", height=450)
    st.plotly_chart(fig_heat, use_container_width=True)

with tab_h2h:
    st.dataframe(h2h, use_container_width=True, hide_index=True)

with tab_tend:
    if not ultimos_local.empty:
        ultimos_local["Goles_Equipo"] = np.where(
            ultimos_local["HomeTeam"] == equipo_local, ultimos_local["FTHG"], ultimos_local["FTAG"]
        )
        fig_line = px.bar(
            ultimos_local.sort_values("Date"),
            x="Date",
            y="Goles_Equipo",
            color="Temporada",
            title=f"Últimos 15 partidos de {equipo_local} (Goles anotados)",
        )
        st.plotly_chart(fig_line, use_container_width=True)
    else:
        st.info("No hay partidos suficientes para graficar la tendencia reciente.")
