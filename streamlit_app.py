import streamlit as st
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
from datetime import datetime
from urllib.parse import quote

# ---------------- CONFIGURACIÓN DE PÁGINA ----------------
st.set_page_config(
    page_title="El Sabor del Chino | Control",
    page_icon="🥢",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Estilos oscuros y botones grandes para uso táctil en celular/tablet
st.markdown("""
<style>
    .stApp {
        background-color: #0e1117;
        color: #f0f2f6;
    }
    div.stButton > button {
        width: 100%;
        min-height: 52px;
        border-radius: 10px;
        font-weight: 600;
        font-size: 15px;
        border: 1px solid #2d3748;
        background-color: #1a202c;
        color: #ffffff;
    }
    div.stButton > button:hover {
        border-color: #f59e0b;
        color: #f59e0b;
    }
    .metric-card {
        background-color: #1a202c;
        padding: 15px;
        border-radius: 12px;
        border: 1px solid #2d3748;
        text-align: center;
        margin-bottom: 10px;
    }
    .metric-title {
        font-size: 13px;
        color: #a0aec0;
        margin-bottom: 4px;
    }
    .metric-val {
        font-size: 22px;
        font-weight: 700;
        color: #f59e0b;
    }
    .metric-sub {
        font-size: 13px;
        color: #68d391;
    }
    .wa-btn {
        display: inline-block;
        background-color: #25D366;
        color: #ffffff !important;
        padding: 8px 14px;
        border-radius: 8px;
        text-decoration: none;
        font-weight: 600;
        font-size: 14px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

# ---------------- CONEXIÓN A GOOGLE SHEETS ----------------
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

@st.cache_resource
def conectar_gsheets():
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    client = gspread.authorize(creds)
    sheet_name = st.secrets.get("SHEET_NAME", "luncheria_el_sabor_del_chino")
    return client.open(sheet_name)

def asegurar_pestana(sh, nombre, encabezados, filas_iniciales=None):
    try:
        ws = sh.worksheet(nombre)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=nombre, rows=1000, cols=max(12, len(encabezados)))
        ws.append_row(encabezados)
        if filas_iniciales:
            for fila in filas_iniciales:
                ws.append_row(fila)
    else:
        valores = ws.get_all_values()
        if not valores:
            ws.append_row(encabezados)
            if filas_iniciales:
                for fila in filas_iniciales:
                    ws.append_row(fila)
    return ws

def inicializar_bd(sh):
    ws_config = asegurar_pestana(
        sh, "Config",
        ["Clave", "Valor"],
        [
            ["Nombre_Negocio", "Lunchería El Sabor del Chino"],
            ["Tasa_Dia", "45.00"],
            ["Telefono_Negocio", "584120000000"]
        ]
    )
    ws_menu = asegurar_pestana(
        sh, "Menu",
        ["Producto", "Categoria", "Precio_USD", "Activo"],
        [
            ["Empanada Carne", "Desayunos", "1.00", "SI"],
            ["Empanada Pollo", "Desayunos", "1.00", "SI"],
            ["Empanada Queso", "Desayunos", "1.00", "SI"],
            ["Pastelito", "Desayunos", "1.20", "SI"],
            ["Perro Caliente", "Comida Rápida", "1.50", "SI"],
            ["Hamburguesa", "Comida Rápida", "3.50", "SI"],
            ["Jugo Natural", "Bebidas", "1.50", "SI"],
            ["Café con Leche", "Bebidas", "1.00", "SI"],
            ["Refresco Lata", "Bebidas", "1.50", "SI"],
            ["Combo 2 Emp + Jugo", "Combos", "3.00", "SI"]
        ]
    )
    ws_ventas = asegurar_pestana(
        sh, "Ventas",
        ["ID", "Fecha", "Hora", "Detalle", "Total_USD", "Tasa", "Total_BS", "Metodo_Pago", "Cliente", "Telefono", "Estado", "Nota"]
    )
    ws_gastos = asegurar_pestana(
        sh, "Gastos",
        ["ID", "Fecha", "Hora", "Concepto", "Monto_USD", "Tasa", "Monto_BS", "Metodo_Pago"]
    )
    return ws_config, ws_menu, ws_ventas, ws_gastos

# ---------------- FUNCIONES AUXILIARES ----------------
def leer_config(ws_config):
    datos = ws_config.get_all_records()
    cfg = {str(d.get("Clave", "")).strip(): str(d.get("Valor", "")).strip() for d in datos if "Clave" in d}
    try:
        tasa_val = float(cfg.get("Tasa_Dia", 45.0))
    except ValueError:
        tasa_val = 45.0
    return {
        "nombre": cfg.get("Nombre_Negocio", "Lunchería El Sabor del Chino"),
        "tasa": tasa_val,
        "telefono": cfg.get("Telefono_Negocio", "")
    }

def actualizar_config(ws_config, clave, valor):
    registros = ws_config.get_all_values()
    for i, row in enumerate(registros, start=1):
        if row and str(row[0]).strip() == clave:
            ws_config.update_cell(i, 2, str(valor))
            return
    ws_config.append_row([clave, str(valor)])

def link_whatsapp(telefono, mensaje):
    tel = "".join(filter(str.isdigit, str(telefono)))
    if len(tel) == 11 and tel.startswith("0"):
        tel = "58" + tel[1:]
    elif len(tel) == 10:
        tel = "58" + tel
    texto = quote(mensaje)
    if tel:
        return f"https://wa.me/{tel}?text={texto}"
    return f"https://wa.me/?text={texto}"

def ahora():
    now = datetime.now()
    return now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")

# ---------------- INICIO DE LA APP ----------------
try:
    sh = conectar_gsheets()
    ws_config, ws_menu, ws_ventas, ws_gastos = inicializar_bd(sh)
    cfg = leer_config(ws_config)
except Exception as e:
    st.error(f"Error conectando a Google Sheets: {e}")
    st.info("Verifica que la hoja exista en tu Google Drive con el nombre exacto de `SHEET_NAME` y esté compartida como Editor con el correo del service account.")
    st.stop()

if "carrito" not in st.session_state:
    st.session_state.carrito = []

# ---------------- ENCABEZADO ----------------
c_head1, c_head2 = st.columns([3, 1])
with c_head1:
    st.title(f"🥢 {cfg['nombre']}")
with c_head2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Tasa del Día</div>
        <div class="metric-val">Bs. {cfg['tasa']:.2f}</div>
    </div>
    """, unsafe_allow_html=True)

# ---------------- PESTAÑAS PRINCIPALES ----------------
tab_caja, tab_cierre, tab_fiados, tab_gastos, tab_config = st.tabs([
    "🛒 Caja Rápida",
    "📊 Cierre del Día",
    "📋 Fiados / Cuentas",
    "💸 Gastos",
    "⚙️ Menú y Tasa"
])

# ==========================================================
# 1. CAJA RÁPIDA (POS)
# ==========================================================
with tab_caja:
    col_prod, col_cart = st.columns([3, 2])

    with col_prod:
        st.subheader("Menú")
        df_menu = pd.DataFrame(ws_menu.get_all_records())
        if not df_menu.empty:
            # Limpia espacios en los nombres de las columnas
            df_menu.columns = [str(c).strip() for c in df_menu.columns]
            df_menu["Precio_USD"] = pd.to_numeric(df_menu["Precio_USD"], errors="coerce").fillna(0.0)

            # Filtro tolerante: acepta SI, si, Sí, o celda vacía como activo
            if "Activo" in df_menu.columns:
                estado_limpio = df_menu["Activo"].astype(str).str.strip().str.upper().str.replace("Í", "I")
                activos = df_menu[estado_limpio.isin(["SI", ""])]
            else:
                activos = df_menu

            # Si por alguna razón el filtro dejó 0 filas, mostramos todo
            if activos.empty:
                activos = df_menu

            categorias = ["Todas"] + sorted(activos["Categoria"].astype(str).str.strip().unique().tolist())
            cat_sel = st.radio("Categoría", categorias, horizontal=True, label_visibility="collapsed")
            if cat_sel != "Todas":
                activos = activos[activos["Categoria"].astype(str).str.strip() == cat_sel]

            cols = st.columns(3)
            for idx, (_, row) in enumerate(activos.iterrows()):
                precio_bs = row["Precio_USD"] * cfg["tasa"]
                with cols[idx % 3]:
                    if st.button(
                        f"{row['Producto']}\n${row['Precio_USD']:.2f} | Bs {precio_bs:.0f}",
                        key=f"prod_{idx}_{row['Producto']}"
                    ):
                        st.session_state.carrito.append({
                            "producto": row["Producto"],
                            "precio_usd": float(row["Precio_USD"])
                        })
                        st.rerun()
        else:
            st.warning("No hay productos cargados en el menú.")

    with col_cart:
        st.subheader("Pedido Actual")
        if st.session_state.carrito:
            resumen = {}
            total_usd = 0.0
            for item in st.session_state.carrito:
                p = item["producto"]
                resumen[p] = resumen.get(p, {"cant": 0, "precio": item["precio_usd"]})
                resumen[p]["cant"] += 1
                total_usd += item["precio_usd"]

            total_bs = total_usd * cfg["tasa"]
            detalle_lista = []
            for p, info in resumen.items():
                sub = info["cant"] * info["precio"]
                st.write(f"**{info['cant']}x** {p} — `${sub:.2f}`")
                detalle_lista.append(f"{info['cant']}x {p}")

            st.divider()
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">TOTAL A COBRAR</div>
                <div class="metric-val">${total_usd:.2f}</div>
                <div class="metric-sub">Bs. {total_bs:,.2f}</div>
            </div>
            """, unsafe_allow_html=True)

            metodo = st.selectbox(
                "Método de Pago",
                ["Efectivo $", "Efectivo Bs", "Pago Móvil", "Punto de Venta", "Zelle", "Fiado"]
            )
            nota = st.text_input("Nota (ej. Para llevar, Sin salsa)", "")
            cliente = ""
            telefono = ""
            estado = "PAGADO"

            if metodo == "Fiado":
                estado = "FIADO"
                cliente = st.text_input("Nombre del Cliente *", placeholder="Obligatorio para fiado")
                telefono = st.text_input("WhatsApp del Cliente", placeholder="Ej: 04121234567")

            c_b1, c_b2 = st.columns(2)
            with c_b1:
                if st.button("🗑️ Limpiar"):
                    st.session_state.carrito = []
                    st.rerun()
            with c_b2:
                if st.button("✅ REGISTRAR VENTA", type="primary"):
                    if metodo == "Fiado" and not cliente.strip():
                        st.error("Escribe el nombre del cliente para registrar el fiado.")
                    else:
                        f_str, h_str = ahora()
                        vid = f"V-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        detalle_txt = ", ".join(detalle_lista)
                        ws_ventas.append_row([
                            vid, f_str, h_str, detalle_txt,
                            round(total_usd, 2), cfg["tasa"], round(total_bs, 2),
                            metodo, cliente.strip(), telefono.strip(), estado, nota.strip()
                        ])
                        msg = (
                            f"*{cfg['nombre']}*\n"
                            f"📅 {f_str} {h_str}\n"
                            f"🧾 Pedido: {detalle_txt}\n"
                            f"💵 Total: ${total_usd:.2f} (Bs. {total_bs:,.2f})\n"
                            f"💳 Pago: {metodo}\n"
                            f"{'⚠️ Estado: PENDIENTE (FIADO)' if estado == 'FIADO' else '✅ Gracias por su compra!'}"
                        )
                        st.session_state.ultimo_recibo = (telefono, msg)
                        st.session_state.carrito = []
                        st.success("¡Venta registrada!")
                        st.rerun()
        else:
            st.info("Toca los productos a la izquierda para armar el pedido.")

        if "ultimo_recibo" in st.session_state:
            tel_r, msg_r = st.session_state.ultimo_recibo
            wa_url = link_whatsapp(tel_r, msg_r)
            st.markdown(f'<a class="wa-btn" href="{wa_url}" target="_blank">📲 Enviar último recibo por WhatsApp</a>', unsafe_allow_html=True)

# ==========================================================
# 2. CIERRE DEL DÍA
# ==========================================================
with tab_cierre:
    st.subheader("Cierre de Caja y Resumen")
    hoy_str, _ = ahora()
    fecha_filtro = st.date_input("Fecha a consultar", value=pd.to_datetime(hoy_str))
    f_sel = fecha_filtro.strftime("%Y-%m-%d")

    df_v = pd.DataFrame(ws_ventas.get_all_records())
    df_g = pd.DataFrame(ws_gastos.get_all_records())

    if not df_v.empty:
        df_v.columns = [str(c).strip() for c in df_v.columns]
        df_v["Total_USD"] = pd.to_numeric(df_v["Total_USD"], errors="coerce").fillna(0.0)
        df_v["Total_BS"] = pd.to_numeric(df_v["Total_BS"], errors="coerce").fillna(0.0)
        v_dia = df_v[df_v["Fecha"].astype(str).str.strip() == f_sel]
    else:
        v_dia = pd.DataFrame()

    if not df_g.empty:
        df_g.columns = [str(c).strip() for c in df_g.columns]
        df_g["Monto_USD"] = pd.to_numeric(df_g["Monto_USD"], errors="coerce").fillna(0.0)
        g_dia = df_g[df_g["Fecha"].astype(str).str.strip() == f_sel]
    else:
        g_dia = pd.DataFrame()

    total_ventas_usd = v_dia["Total_USD"].sum() if not v_dia.empty else 0.0
    total_cobrado_usd = v_dia[v_dia["Estado"].astype(str).str.upper().str.strip() == "PAGADO"]["Total_USD"].sum() if not v_dia.empty else 0.0
    total_fiado_usd = v_dia[v_dia["Estado"].astype(str).str.upper().str.strip() == "FIADO"]["Total_USD"].sum() if not v_dia.empty else 0.0
    total_gastos_usd = g_dia["Monto_USD"].sum() if not g_dia.empty else 0.0
    neto_caja_usd = total_cobrado_usd - total_gastos_usd

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Vendido Total", f"${total_ventas_usd:.2f}", f"Bs {total_ventas_usd * cfg['tasa']:,.0f}")
    m2.metric("Cobrado Hoy", f"${total_cobrado_usd:.2f}")
    m3.metric("Fiado Hoy", f"${total_fiado_usd:.2f}")
    m4.metric("Gastos Hoy", f"${total_gastos_usd:.2f}")

    st.success(f"**💰 Neto en Caja (Cobrado - Gastos):** `${neto_caja_usd:.2f}` (aprox. `Bs. {neto_caja_usd * cfg['tasa']:,.2f}`)")

    if not v_dia.empty:
        st.write("**Desglose por Método de Pago**")
        resumen_mp = v_dia.groupby("Metodo_Pago")[["Total_USD", "Total_BS"]].sum().reset_index()
        st.dataframe(resumen_mp, use_container_width=True, hide_index=True)

        st.write("**Detalle de Ventas del Día**")
        st.dataframe(v_dia[["Hora", "Detalle", "Total_USD", "Total_BS", "Metodo_Pago", "Estado", "Cliente"]], use_container_width=True, hide_index=True)
    else:
        st.info("No hay ventas registradas en esta fecha.")

# ==========================================================
# 3. FIADOS / CUENTAS POR COBRAR
# ==========================================================
with tab_fiados:
    st.subheader("Cuentas Pendientes (Fiados)")
    valores_v = ws_ventas.get_all_records()
    pendientes = []
    for idx, row in enumerate(valores_v, start=2):
        if str(row.get("Estado", "")).strip().upper() == "FIADO":
            row["_fila"] = idx
            pendientes.append(row)

    if pendientes:
        df_p = pd.DataFrame(pendientes)
        df_p["Total_USD"] = pd.to_numeric(df_p["Total_USD"], errors="coerce").fillna(0.0)
        total_por_cobrar = df_p["Total_USD"].sum()
        st.warning(f"**Total en la calle por cobrar:** `${total_por_cobrar:.2f}` (aprox. `Bs. {total_por_cobrar * cfg['tasa']:,.2f}`)")

        for p in pendientes:
            bs_actual = float(p["Total_USD"]) * cfg["tasa"]
            with st.expander(f"👤 {p['Cliente']} — ${float(p['Total_USD']):.2f} (Bs {bs_actual:,.0f}) | {p['Fecha']}"):
                st.write(f"**Pedido:** {p['Detalle']}")
                st.write(f"**Nota:** {p.get('Nota', '')}")
                c1, c2 = st.columns(2)
                with c1:
                    msg_cobro = (
                        f"Hola *{p['Cliente']}*, te saludamos de *{cfg['nombre']}*.\n"
                        f"Tienes una cuenta pendiente del {p['Fecha']}:\n"
                        f"🧾 {p['Detalle']}\n"
                        f"💵 Total: ${float(p['Total_USD']):.2f} (Bs. {bs_actual:,.2f} a tasa del día).\n"
                        f"¡Gracias!"
                    )
                    st.markdown(f'<a class="wa-btn" href="{link_whatsapp(p.get("Telefono", ""), msg_cobro)}" target="_blank">📲 Cobrar por WhatsApp</a>', unsafe_allow_html=True)
                with c2:
                    if st.button("✅ Marcar como PAGADO", key=f"pagar_{p['_fila']}"):
                        ws_ventas.update_cell(p["_fila"], 8, "Pagado (Era Fiado)")
                        ws_ventas.update_cell(p["_fila"], 11, "PAGADO")
                        st.success("Cuenta saldada.")
                        st.rerun()
    else:
        st.success("🎉 ¡No hay fiados pendientes!")

# ==========================================================
# 4. GASTOS
# ==========================================================
with tab_gastos:
    st.subheader("Registrar Gasto / Salida de Caja")
    with st.form("form_gasto", clear_on_submit=True):
        concepto = st.text_input("Concepto (ej. Queso, Harina, Hielo, Aceite)")
        c_g1, c_g2 = st.columns(2)
        with c_g1:
            monto_usd = st.number_input("Monto en USD ($)", min_value=0.0, step=0.5, format="%.2f")
        with c_g2:
            metodo_g = st.selectbox("Pagado con", ["Efectivo $", "Efectivo Bs", "Pago Móvil", "Zelle"])
        btn_g = st.form_submit_button("Guardar Gasto", type="primary")
        if btn_g:
            if not concepto.strip() or monto_usd <= 0:
                st.error("Ingresa un concepto y un monto mayor a 0.")
            else:
                f_str, h_str = ahora()
                gid = f"G-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                monto_bs = monto_usd * cfg["tasa"]
                ws_gastos.append_row([gid, f_str, h_str, concepto.strip(), round(monto_usd, 2), cfg["tasa"], round(monto_bs, 2), metodo_g])
                st.success("Gasto registrado.")
                st.rerun()

    st.write("**Últimos gastos registrados**")
    df_g_all = pd.DataFrame(ws_gastos.get_all_records())
    if not df_g_all.empty:
        st.dataframe(df_g_all.tail(15).iloc[::-1], use_container_width=True, hide_index=True)

# ==========================================================
# 5. MENÚ Y CONFIGURACIÓN
# ==========================================================
with tab_config:
    st.subheader("Configuración del Negocio")
    with st.form("form_cfg"):
        nuevo_nombre = st.text_input("Nombre de la Lunchería", value=cfg["nombre"])
        nueva_tasa = st.number_input("Tasa del Día (Bs por $)", value=float(cfg["tasa"]), min_value=0.01, step=0.5, format="%.2f")
        nuevo_tel = st.text_input("Teléfono del Negocio", value=cfg["telefono"])
        if st.form_submit_button("Actualizar Configuración", type="primary"):
            actualizar_config(ws_config, "Nombre_Negocio", nuevo_nombre.strip())
            actualizar_config(ws_config, "Tasa_Dia", f"{nueva_tasa:.2f}")
            actualizar_config(ws_config, "Telefono_Negocio", nuevo_tel.strip())
            st.success("Configuración actualizada.")
            st.rerun()

    st.divider()
    st.subheader("Agregar Producto al Menú")
    with st.form("form_menu", clear_on_submit=True):
        c_m1, c_m2, c_m3 = st.columns(3)
        with c_m1:
            p_nom = st.text_input("Nombre del Producto")
        with c_m2:
            p_cat = st.selectbox("Categoría", ["Desayunos", "Comida Rápida", "Bebidas", "Combos", "Otros"])
        with c_m3:
            p_pre = st.number_input("Precio USD ($)", min_value=0.1, step=0.25, format="%.2f")
        if st.form_submit_button("Agregar al Menú"):
            if p_nom.strip():
                ws_menu.append_row([p_nom.strip(), p_cat, f"{p_pre:.2f}", "SI"])
                st.success(f"'{p_nom}' agregado al menú.")
                st.rerun()
            else:
                st.error("Escribe el nombre del producto.")
