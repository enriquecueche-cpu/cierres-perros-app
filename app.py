"""Interfaz web Streamlit para procesar cierres de turno (Google Sheets + Sistema Administrativo)."""

from __future__ import annotations

import json
import os
from datetime import date

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from auth import (
    AUTH_DB_PATH,
    PERMISOS_LABELS,
    PERMISOS_OPERADOR,
    PERMISOS_TODOS,
    authenticate,
    delete_user,
    ensure_master_from_secrets,
    load_users,
    upsert_user,
)
from catalog import build_alias_lookup, map_product_to_sku
from extractor import (
    CierreExtraido,
    ItemVenta,
    demo_cierre_sistema_2026_12_29,
    extraer_cierre_de_bytes,
    validar_cierre,
)
from storage import (
    DEFAULT_DB_PATH,
    compute_salidas_inventario,
    load_workbook_dict,
    save_workbook_dict,
    upsert_cierre,
    workbook_to_bytes,
)

load_dotenv()

st.set_page_config(
    page_title="Cierres & Costos · Perros Calientes",
    page_icon="🌭",
    layout="wide",
)

TURNOS_OPCIONES = [
    "T1_Mañana",
    "T2_Tarde",
    "T3_15a23",
]


def _get_sheets() -> dict[str, pd.DataFrame]:
    if "sheets" not in st.session_state:
        st.session_state.sheets = load_workbook_dict(DEFAULT_DB_PATH)
    return st.session_state.sheets


def _cierre_to_draft(cierre: CierreExtraido, alias_lookup: dict[str, dict], fecha_default: str, turno_default: str) -> dict:
    _, estado = validar_cierre(cierre)
    rows = []
    for item in cierre.items:
        sku, precio_cat = map_product_to_sku(item.producto_raw, alias_lookup)
        total_usd = item.total_usd
        if total_usd is None:
            p = item.precio_unit_usd if item.precio_unit_usd is not None else precio_cat
            total_usd = round(item.cantidad * p, 2) if p is not None else 0.0
        rows.append(
            {
                "producto_raw": item.producto_raw,
                "sku": sku,
                "cantidad": float(item.cantidad),
                "total_usd": float(total_usd),
            }
        )

    return {
        "origen": cierre.origen,
        "fecha": cierre.fecha or fecha_default,
        "turno": cierre.turno or turno_default,
        "responsable": cierre.responsable or "",
        "tasa_cambio": cierre.tasa_cambio,
        "pago_movil_bs": cierre.pago_movil_bs,
        "efectivo_bs": cierre.efectivo_bs,
        "divisa_usd": cierre.divisa_usd,
        "fondo_caja_bs": cierre.fondo_caja_bs,
        "fondo_caja_usd": cierre.fondo_caja_usd,
        "total_unidades_reportado": cierre.total_unidades_reportado,
        "total_usd_reportado": cierre.total_usd_reportado,
        "estado_validacion": estado,
        "items_df": pd.DataFrame(rows, columns=["producto_raw", "sku", "cantidad", "total_usd"]),
    }


def _revalidate_draft(draft: dict) -> str:
    df: pd.DataFrame = draft["items_df"]
    items = [
        ItemVenta(
            producto_raw=str(r["producto_raw"]),
            cantidad=float(r["cantidad"] or 0.0),
            total_usd=float(r["total_usd"]) if pd.notna(r["total_usd"]) else None,
        )
        for _, r in df.iterrows()
        if str(r.get("producto_raw", "")).strip() and float(r.get("cantidad") or 0.0) > 0
    ]
    tmp = CierreExtraido(
        origen=draft["origen"],
        total_unidades_reportado=draft.get("total_unidades_reportado"),
        total_usd_reportado=draft.get("total_usd_reportado"),
        items=items,
    )
    _, estado = validar_cierre(tmp)
    return estado


def _get_secret(key: str, default: str = "") -> str:
    val = os.environ.get(key, "")
    if not val:
        try:
            val = str(st.secrets.get(key, "") or "")
        except Exception:
            val = ""
    return val.strip() or default


def _require_login() -> dict:
    """Autentica usuarios por correo/contraseña cuando ENABLE_AUTH=true."""
    auth_enabled = _get_secret("ENABLE_AUTH", "false").lower() in ("1", "true", "yes", "si", "sí")
    if not auth_enabled:
        return {
            "email": "modo-prueba@local",
            "nombre": "Administrador (Modo prueba)",
            "rol": "Admin Maestro",
            "es_maestro": True,
            "activo": True,
            "permisos": dict(PERMISOS_TODOS),
        }

    secret_user = _get_secret("ADMIN_EMAIL") or _get_secret("APP_USER")
    secret_pass = _get_secret("ADMIN_PASSWORD") or _get_secret("APP_PASSWORD")
    users = ensure_master_from_secrets(secret_user, secret_pass, AUTH_DB_PATH)

    # Si aún no existe ningún usuario, pantalla única para crear el Admin Maestro
    if not users:
        st.title("🌭 Cierres & Costos")
        st.subheader("Configurar Administrador Maestro (primer inicio)")
        st.caption(
            "Crea tu cuenta principal para gestionar usuarios, correos, contraseñas y permisos personalizados."
        )
        with st.form("setup_master_form"):
            m_nombre = st.text_input("Nombre del administrador", value="Administrador")
            m_email = st.text_input("Correo electrónico maestro", placeholder="tu_correo@ejemplo.com")
            m_pass = st.text_input("Contraseña", type="password")
            m_pass2 = st.text_input("Confirmar contraseña", type="password")
            btn_setup = st.form_submit_button("Crear Administrador Maestro", type="primary", use_container_width=True)
        if btn_setup:
            if m_pass != m_pass2:
                st.error("Las contraseñas no coinciden.")
            else:
                try:
                    updated_users = upsert_user(
                        users=[],
                        email=m_email,
                        nombre=m_nombre,
                        rol="Admin Maestro",
                        permisos=PERMISOS_TODOS,
                        password=m_pass,
                        activo=True,
                        es_maestro=True,
                        path=AUTH_DB_PATH,
                    )
                    st.session_state.current_user = updated_users[0]
                    st.success("Administrador Maestro creado.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        st.stop()

    # Si ya hay sesión iniciada, refresca permisos desde disco
    current = st.session_state.get("current_user")
    if current:
        refreshed = next(
            (u for u in users if u.get("email") == current.get("email") and u.get("activo", True)),
            None,
        )
        if refreshed is not None:
            st.session_state.current_user = refreshed
            return refreshed
        st.session_state.pop("current_user", None)

    st.title("🌭 Cierres & Costos")
    st.subheader("Iniciar sesión")
    with st.form("login_form"):
        u = st.text_input("Correo electrónico (o usuario maestro)")
        p = st.text_input("Contraseña", type="password")
        submitted = st.form_submit_button("Entrar", type="primary", use_container_width=True)
    if submitted:
        user_obj = authenticate(u, p, AUTH_DB_PATH)
        if user_obj is not None:
            st.session_state.current_user = user_obj
            st.rerun()
        else:
            st.error("Correo/usuario o contraseña incorrectos, o cuenta desactivada.")
    st.stop()


current_user = _require_login()
perms: dict[str, bool] = (
    dict(PERMISOS_TODOS)
    if current_user.get("es_maestro")
    else {k: bool(current_user.get("permisos", {}).get(k, False)) for k in PERMISOS_LABELS}
)

# ---------- SIDEBAR ----------
sheets = _get_sheets()
alias_lookup = build_alias_lookup(sheets["Catalogo_Productos"])

with st.sidebar:
    st.header("⚙️ Configuración")
    st.caption(f"👤 **{current_user.get('nombre', '')}**  \n{current_user.get('email', '')}  \nRol: `{current_user.get('rol', 'Usuario')}`")
    if st.button("🚪 Cerrar sesión", use_container_width=True):
        st.session_state.pop("current_user", None)
        st.rerun()
    st.divider()

    default_api_key = _get_secret("GEMINI_API_KEY")
    if perms.get("perm_procesar") or perms.get("perm_usuarios"):
        api_key_input = st.text_input(
            "GEMINI_API_KEY",
            value=default_api_key,
            type="password",
            help="Necesaria solo para leer imágenes reales con Gemini Vision. Puedes probar sin clave con el botón de ejemplo.",
        )
        model_name = st.selectbox(
            "Modelo de visión",
            options=["gemini-2.5-flash", "gemini-2.5-pro"],
            index=0,
        )
        st.divider()
    else:
        api_key_input = default_api_key
        model_name = "gemini-2.5-flash"

    cab_df = sheets["Cierres_Cabecera"]
    if perms.get("perm_resumen") or perms.get("perm_exportar"):
        st.metric("Cierres guardados", len(cab_df))
        if not cab_df.empty:
            total_hist = pd.to_numeric(cab_df["total_usd_items"], errors="coerce").fillna(0).sum()
            st.metric("Ventas acumuladas (USD)", f"${total_hist:,.2f}")

    if perms.get("perm_exportar"):
        st.download_button(
            label="⬇️ Descargar Excel maestro",
            data=workbook_to_bytes(sheets),
            file_name="cierres_maestro.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        st.caption(f"Archivo local: `{DEFAULT_DB_PATH}`")


# ---------- MAIN ----------
st.title("🌭 Control de Cierres, Ventas y Costos")
st.caption(
    "Convierte las imágenes de cierre (Google Sheets + Sistema Administrativo) en una hoja de cálculo normalizada "
    "con explosión de recetas y desincorporación de inventario."
)

tab_procesar, tab_resumen, tab_catalogo, tab_exportar, tab_usuarios = st.tabs(
    [
        "📤 Procesar Cierre",
        "📊 Resumen & Costos",
        "🗂️ Catálogo & Recetas",
        "📁 Tablas & Exportar",
        "👥 Usuarios",
    ]
)

# ---------- TAB 1: PROCESAR CIERRE ----------
with tab_procesar:
    if not perms.get("perm_procesar"):
        st.warning("No tienes permiso para procesar cierres. Solicita acceso al Administrador Maestro.")
    else:
        c1, c2, c3 = st.columns([1, 1, 1])
        with c1:
            fecha_sel = st.date_input("Fecha del turno", value=date(2026, 12, 29))
        with c2:
            turno_sel = st.selectbox("Turno", options=TURNOS_OPCIONES, index=2)
        with c3:
            resp_sel = st.text_input("Responsable (opcional)", placeholder="Ej. Lis")

        u1, u2 = st.columns(2)
        with u1:
            img_sheets = st.file_uploader(
                "Imagen 1 · Hoja de Google Sheets / Excel",
                type=["jpg", "jpeg", "png", "webp"],
                key="uploader_sheets",
            )
            if img_sheets:
                st.image(img_sheets, caption="Google Sheets / Excel", use_container_width=True)
        with u2:
            img_sistema = st.file_uploader(
                "Imagen 2 · Sistema Administrativo (Resumen de Ventas Productos)",
                type=["jpg", "jpeg", "png", "webp"],
                key="uploader_sistema",
            )
            if img_sistema:
                st.image(img_sistema, caption="Sistema Administrativo", use_container_width=True)

        b1, b2 = st.columns([1, 1])
        with b1:
            btn_extraer = st.button(
                "✨ Extraer imágenes con Gemini Vision",
                type="primary",
                use_container_width=True,
                disabled=(img_sheets is None and img_sistema is None),
            )
        with b2:
            btn_demo = st.button(
                "🧪 Cargar ejemplo real (Sistema · 2026-12-29)",
                use_container_width=True,
            )

        if btn_demo:
            demo = demo_cierre_sistema_2026_12_29()
            draft = _cierre_to_draft(demo, alias_lookup, str(fecha_sel), turno_sel)
            if resp_sel:
                draft["responsable"] = resp_sel
            st.session_state.drafts = [draft]
            st.success("Ejemplo real cargado (151 unidades · $449.30). Revisa la tabla y pulsa Guardar.")

        if btn_extraer:
            if not api_key_input.strip():
                st.error("Ingresa tu `GEMINI_API_KEY` en la barra lateral para procesar imágenes reales.")
            else:
                new_drafts = []
                with st.spinner("Extrayendo datos de las imágenes con Gemini Vision..."):
                    try:
                        if img_sheets is not None:
                            c_sh = extraer_cierre_de_bytes(
                                img_sheets.getvalue(),
                                img_sheets.type or "image/jpeg",
                                "google_sheets",
                                api_key=api_key_input,
                                model=model_name,
                            )
                            d_sh = _cierre_to_draft(c_sh, alias_lookup, str(fecha_sel), turno_sel)
                            if resp_sel and not d_sh["responsable"]:
                                d_sh["responsable"] = resp_sel
                            new_drafts.append(d_sh)

                        if img_sistema is not None:
                            c_sys = extraer_cierre_de_bytes(
                                img_sistema.getvalue(),
                                img_sistema.type or "image/jpeg",
                                "sistema_administrativo",
                                api_key=api_key_input,
                                model=model_name,
                            )
                            d_sys = _cierre_to_draft(c_sys, alias_lookup, str(fecha_sel), turno_sel)
                            if resp_sel and not d_sys["responsable"]:
                                d_sys["responsable"] = resp_sel
                            new_drafts.append(d_sys)

                        st.session_state.drafts = new_drafts
                        st.success(f"Extracción completada ({len(new_drafts)} cierre(s)). Revisa y confirma antes de guardar.")
                    except Exception as exc:
                        st.error(f"Error al extraer con Gemini Vision: {exc}")

        # Mostrar borradores editables para revisión humana
        drafts = st.session_state.get("drafts", [])
        if drafts:
            st.divider()
            st.subheader("📝 Revisión y validación antes de guardar")
            skus_disponibles = sorted(sheets["Catalogo_Productos"]["sku"].dropna().astype(str).unique().tolist())

            edited_drafts = []
            for idx, d in enumerate(drafts):
                label_origen = "Google Sheets / Excel" if d["origen"] == "google_sheets" else "Sistema Administrativo"
                with st.expander(f"{label_origen} · {d['fecha']} · {d['turno']} — {d['estado_validacion']}", expanded=True):
                    h1, h2, h3, h4 = st.columns(4)
                    with h1:
                        d["fecha"] = st.text_input("Fecha (YYYY-MM-DD)", value=str(d["fecha"]), key=f"f_{idx}")
                    with h2:
                        d["turno"] = st.text_input("Turno", value=str(d["turno"]), key=f"t_{idx}")
                    with h3:
                        d["responsable"] = st.text_input("Responsable", value=str(d["responsable"]), key=f"r_{idx}")
                    with h4:
                        tasa_val = d["tasa_cambio"] if d["tasa_cambio"] is not None else 0.0
                        tasa_in = st.number_input("Tasa Bs/USD", value=float(tasa_val), min_value=0.0, format="%.2f", key=f"tc_{idx}")
                        d["tasa_cambio"] = tasa_in if tasa_in > 0 else None

                    m1, m2, m3 = st.columns(3)
                    with m1:
                        pm_in = st.number_input("Pago Móvil (Bs)", value=float(d["pago_movil_bs"] or 0.0), min_value=0.0, format="%.2f", key=f"pm_{idx}")
                        d["pago_movil_bs"] = pm_in if pm_in > 0 else None
                    with m2:
                        ef_in = st.number_input("Efectivo (Bs)", value=float(d["efectivo_bs"] or 0.0), min_value=0.0, format="%.2f", key=f"ef_{idx}")
                        d["efectivo_bs"] = ef_in if ef_in > 0 else None
                    with m3:
                        dv_in = st.number_input("Divisa (USD)", value=float(d["divisa_usd"] or 0.0), min_value=0.0, format="%.2f", key=f"dv_{idx}")
                        d["divisa_usd"] = dv_in if dv_in > 0 else None

                    edited_df = st.data_editor(
                        d["items_df"],
                        num_rows="dynamic",
                        use_container_width=True,
                        key=f"editor_{idx}",
                        column_config={
                            "producto_raw": st.column_config.TextColumn("Producto (imagen)", required=True),
                            "sku": st.column_config.SelectboxColumn(
                                "SKU Catálogo",
                                options=skus_disponibles + list(
                                    {
                                        str(x)
                                        for x in d["items_df"]["sku"].tolist()
                                        if str(x).startswith("SIN_MAPEAR::")
                                    }
                                ),
                                required=True,
                            ),
                            "cantidad": st.column_config.NumberColumn("Cantidad", min_value=0.0, step=1.0),
                            "total_usd": st.column_config.NumberColumn("Total USD", min_value=0.0, format="%.2f"),
                        },
                    )
                    d["items_df"] = edited_df
                    d["estado_validacion"] = _revalidate_draft(d)

                    suma_u = float(pd.to_numeric(edited_df["cantidad"], errors="coerce").fillna(0).sum())
                    suma_usd = float(pd.to_numeric(edited_df["total_usd"], errors="coerce").fillna(0).sum())
                    sin_mapear = edited_df["sku"].astype(str).str.startswith("SIN_MAPEAR::").sum()

                    k1, k2, k3 = st.columns(3)
                    k1.metric("Suma unidades", f"{suma_u:g}")
                    k2.metric("Suma USD", f"${suma_usd:,.2f}")
                    k3.metric("Estado validación", d["estado_validacion"])

                    if sin_mapear > 0:
                        st.warning(
                            f"Hay {sin_mapear} producto(s) sin SKU mapeado (`SIN_MAPEAR::...`). "
                            "Asígnale un SKU aquí o agrégalo en la pestaña Catálogo & Recetas."
                        )
                    edited_drafts.append(d)

            if st.button("💾 Guardar cierre(s) en Excel maestro", type="primary", use_container_width=True):
                updated = sheets
                for d in edited_drafts:
                    df_items = d["items_df"].copy()
                    df_items["cantidad"] = pd.to_numeric(df_items["cantidad"], errors="coerce").fillna(0.0)
                    df_items["total_usd"] = pd.to_numeric(df_items["total_usd"], errors="coerce").fillna(0.0)
                    df_items = df_items[df_items["cantidad"] > 0]

                    id_cierre = f"{d['fecha']}_{d['turno']}_{d['origen']}"
                    cab_row = {
                        "id_cierre": id_cierre,
                        "fecha": d["fecha"],
                        "turno": d["turno"],
                        "responsable": d["responsable"],
                        "origen": d["origen"],
                        "tasa_cambio": d["tasa_cambio"],
                        "total_unidades": round(float(df_items["cantidad"].sum()), 2),
                        "total_usd_items": round(float(df_items["total_usd"].sum()), 2),
                        "total_usd_reportado": d["total_usd_reportado"],
                        "pago_movil_bs": d["pago_movil_bs"],
                        "efectivo_bs": d["efectivo_bs"],
                        "divisa_usd": d["divisa_usd"],
                        "fondo_caja_bs": d["fondo_caja_bs"],
                        "fondo_caja_usd": d["fondo_caja_usd"],
                        "estado_validacion": d["estado_validacion"],
                    }
                    det_rows = [
                        {
                            "id_cierre": id_cierre,
                            "fecha": d["fecha"],
                            "turno": d["turno"],
                            "origen": d["origen"],
                            "producto_raw": str(r["producto_raw"]),
                            "sku": str(r["sku"]),
                            "cantidad": float(r["cantidad"]),
                            "total_usd": round(float(r["total_usd"]), 2),
                        }
                        for _, r in df_items.iterrows()
                    ]
                    updated = upsert_cierre(updated, cab_row, det_rows, DEFAULT_DB_PATH)

                st.session_state.sheets = updated
                st.session_state.drafts = []
                st.success("✅ Cierre(s) guardado(s) y `Salidas_Inventario` recalculado.")
                st.rerun()


# ---------- TAB 2: RESUMEN & COSTOS ----------
with tab_resumen:
    if not perms.get("perm_resumen"):
        st.warning("No tienes permiso para ver el resumen de ventas y costos.")
    else:
        cab = sheets["Cierres_Cabecera"]
        det = sheets["Ventas_Detalle"]
        sal = sheets["Salidas_Inventario"]

        if cab.empty:
            st.info(
                "Aún no hay cierres guardados. Ve a **📤 Procesar Cierre** y sube tus fotos o pulsa "
                "**🧪 Cargar ejemplo real** para ver los reportes y costos."
            )
        else:
            fechas = sorted(cab["fecha"].astype(str).unique().tolist(), reverse=True)
            filtro_fecha = st.multiselect("Filtrar por fecha", options=fechas, default=fechas)
            cab_f = cab[cab["fecha"].astype(str).isin(filtro_fecha)]
            det_f = det[det["fecha"].astype(str).isin(filtro_fecha)]
            sal_f = sal[sal["fecha"].astype(str).isin(filtro_fecha)]

            ventas_usd = float(pd.to_numeric(det_f["total_usd"], errors="coerce").fillna(0).sum())
            unidades = float(pd.to_numeric(det_f["cantidad"], errors="coerce").fillna(0).sum())
            costo_inv = float(pd.to_numeric(sal_f["costo_total_usd"], errors="coerce").fillna(0).sum()) if not sal_f.empty else 0.0
            margen = ventas_usd - costo_inv
            margen_pct = (margen / ventas_usd * 100) if ventas_usd > 0 else 0.0

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Ventas Totales (USD)", f"${ventas_usd:,.2f}")
            k2.metric("Unidades Vendidas", f"{unidades:,.0f}")
            k3.metric("Costo Inventario (COGS)", f"${costo_inv:,.2f}")
            k4.metric("Margen Bruto Est.", f"${margen:,.2f}", f"{margen_pct:.1f}%")

            st.subheader("Cierres por día y turno (suma de ambos cierres)")
            resumen_dia = (
                cab_f.groupby(["fecha", "turno"], as_index=False)
                .agg(
                    cierres=("id_cierre", "count"),
                    unidades=("total_unidades", "sum"),
                    total_usd=("total_usd_items", "sum"),
                )
                .sort_values(["fecha", "turno"], ascending=[False, True])
            )
            st.dataframe(resumen_dia, use_container_width=True, hide_index=True)

            c_left, c_right = st.columns(2)
            with c_left:
                st.subheader("Ventas USD por producto (SKU)")
                por_sku = (
                    det_f.groupby("sku", as_index=False)
                    .agg(cantidad=("cantidad", "sum"), total_usd=("total_usd", "sum"))
                    .sort_values("total_usd", ascending=False)
                )
                st.bar_chart(por_sku.set_index("sku")["total_usd"])
                st.dataframe(por_sku, use_container_width=True, hide_index=True)

            with c_right:
                st.subheader("Desincorporación de inventario (insumos)")
                if sal_f.empty:
                    st.warning("No hay recetas configuradas para los SKU vendidos.")
                else:
                    por_insumo = (
                        sal_f.groupby(["sku_insumo", "nombre_insumo", "unidad"], as_index=False)
                        .agg(
                            cantidad_desincorporada=("cantidad_desincorporada", "sum"),
                            costo_total_usd=("costo_total_usd", "sum"),
                        )
                        .sort_values("costo_total_usd", ascending=False)
                    )
                    st.dataframe(por_insumo, use_container_width=True, hide_index=True)


# ---------- TAB 3: CATÁLOGO & RECETAS ----------
with tab_catalogo:
    if not perms.get("perm_catalogo"):
        st.warning("No tienes permiso para editar el catálogo ni las recetas.")
    else:
        st.subheader("Catálogo de productos y alias")
        st.caption("Usa `|` para separar varios alias (ej. `PERRO DE|PERRO|PERRISH`).")
        cat_edit = st.data_editor(
            sheets["Catalogo_Productos"],
            num_rows="dynamic",
            use_container_width=True,
            key="cat_editor",
        )
        if st.button("💾 Guardar catálogo", key="save_cat"):
            sheets["Catalogo_Productos"] = cat_edit
            save_workbook_dict(sheets, DEFAULT_DB_PATH)
            st.success("Catálogo actualizado.")
            st.rerun()

        st.divider()
        st.subheader("Recetas / Escandallo (BOM) para costeo e inventario")
        st.caption("Edita aquí los costos reales de compra de cada insumo para calcular tu margen exacto.")
        rec_edit = st.data_editor(
            sheets["Recetas_Insumos"],
            num_rows="dynamic",
            use_container_width=True,
            key="rec_editor",
        )
        if st.button("💾 Guardar recetas y recalcular costos", key="save_rec"):
            sheets["Recetas_Insumos"] = rec_edit
            sheets["Salidas_Inventario"] = compute_salidas_inventario(sheets["Ventas_Detalle"], rec_edit)
            save_workbook_dict(sheets, DEFAULT_DB_PATH)
            st.success("Recetas guardadas y `Salidas_Inventario` recalculado.")
            st.rerun()


# ---------- TAB 4: TABLAS & EXPORTAR ----------
with tab_exportar:
    if not perms.get("perm_exportar"):
        st.warning("No tienes permiso para ver o descargar las tablas.")
    else:
        st.subheader("Vista previa de las 5 pestañas normalizadas")
        sheet_name = st.selectbox(
            "Selecciona pestaña",
            options=[
                "Cierres_Cabecera",
                "Ventas_Detalle",
                "Salidas_Inventario",
                "Catalogo_Productos",
                "Recetas_Insumos",
            ],
        )
        df_sel = sheets[sheet_name]
        st.dataframe(df_sel, use_container_width=True, hide_index=True)
        st.download_button(
            label=f"⬇️ Descargar {sheet_name}.csv",
            data=df_sel.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{sheet_name}.csv",
            mime="text/csv",
        )

# ---------- TAB 5: USUARIOS & PERMISOS ----------
with tab_usuarios:
    if not perms.get("perm_usuarios"):
        st.warning("Solo el Administrador Maestro (o un usuario autorizado) puede gestionar usuarios y facultades.")
    else:
        st.subheader("👥 Gestión de usuarios y facultades")
        st.caption(
            "Crea usuarios con correo electrónico y contraseña, activa o desactiva su acceso y define "
            "exactamente qué secciones puede usar cada uno."
        )
        users_list = load_users(AUTH_DB_PATH)

        if users_list:
            tabla_u = []
            for u in users_list:
                up = u.get("permisos", {})
                facultades = [lbl for k, lbl in PERMISOS_LABELS.items() if u.get("es_maestro") or up.get(k)]
                tabla_u.append(
                    {
                        "Correo": u.get("email", ""),
                        "Nombre": u.get("nombre", ""),
                        "Rol": u.get("rol", ""),
                        "Activo": "✅" if u.get("activo", True) else "⛔",
                        "Maestro": "⭐" if u.get("es_maestro") else "",
                        "Facultades": ", ".join(facultades) if facultades else "Ninguna",
                    }
                )
            st.dataframe(pd.DataFrame(tabla_u), use_container_width=True, hide_index=True)

            st.download_button(
                label="⬇️ Descargar respaldo usuarios.json",
                data=json.dumps(users_list, indent=2, ensure_ascii=False).encode("utf-8"),
                file_name="usuarios.json",
                mime="application/json",
            )

        st.divider()
        col_new, col_edit = st.columns(2)

        with col_new:
            st.markdown("#### ➕ Agregar nuevo usuario")
            with st.form("create_user_form", clear_on_submit=True):
                n_nombre = st.text_input("Nombre completo", placeholder="Ej. Lis Pérez")
                n_email = st.text_input("Correo electrónico", placeholder="encargado@negocio.com")
                n_pass = st.text_input("Contraseña inicial", type="password")
                n_rol = st.selectbox("Rol sugerido", ["Encargado", "Cajero", "Contador", "Gerente", "Personalizado"])
                st.caption("Facultades personalizadas:")
                n_perms = {}
                for pk, plabel in PERMISOS_LABELS.items():
                    n_perms[pk] = st.checkbox(
                        plabel,
                        value=bool(PERMISOS_OPERADOR.get(pk, False)),
                        key=f"new_{pk}",
                    )
                btn_create = st.form_submit_button("Crear usuario", type="primary", use_container_width=True)
            if btn_create:
                try:
                    upsert_user(
                        users=users_list,
                        email=n_email,
                        nombre=n_nombre,
                        rol=n_rol,
                        permisos=n_perms,
                        password=n_pass,
                        activo=True,
                        es_maestro=False,
                        path=AUTH_DB_PATH,
                    )
                    st.success(f"Usuario {n_email} creado.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

        with col_edit:
            st.markdown("#### ✏️ Editar usuario / facultades")
            emails = [u.get("email", "") for u in users_list]
            if emails:
                sel_email = st.selectbox("Selecciona un usuario", options=emails, key="edit_user_sel")
                sel_u = next(u for u in users_list if u.get("email") == sel_email)
                is_master_sel = bool(sel_u.get("es_maestro"))

                with st.form("edit_user_form"):
                    e_nombre = st.text_input("Nombre", value=sel_u.get("nombre", ""))
                    e_rol = st.text_input("Rol", value=sel_u.get("rol", "Usuario"), disabled=is_master_sel)
                    e_activo = st.checkbox("Cuenta activa", value=bool(sel_u.get("activo", True)), disabled=is_master_sel)
                    e_pass = st.text_input(
                        "Nueva contraseña (dejar vacío para no cambiar)",
                        type="password",
                    )
                    st.caption("Facultades personalizadas:")
                    e_perms = {}
                    for pk, plabel in PERMISOS_LABELS.items():
                        cur_val = True if is_master_sel else bool(sel_u.get("permisos", {}).get(pk, False))
                        e_perms[pk] = st.checkbox(
                            plabel,
                            value=cur_val,
                            disabled=is_master_sel,
                            key=f"edit_{sel_email}_{pk}",
                        )
                    btn_save_u = st.form_submit_button("Guardar cambios", type="primary", use_container_width=True)
                if btn_save_u:
                    try:
                        upsert_user(
                            users=users_list,
                            email=sel_email,
                            nombre=e_nombre,
                            rol=e_rol,
                            permisos=e_perms,
                            password=e_pass if e_pass else None,
                            activo=e_activo,
                            es_maestro=is_master_sel,
                            path=AUTH_DB_PATH,
                        )
                        st.success(f"Cambios guardados para {sel_email}.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

                if not is_master_sel:
                    if st.button(f"🗑️ Eliminar usuario {sel_email}", key="del_user_btn"):
                        try:
                            delete_user(users_list, sel_email, AUTH_DB_PATH)
                            st.success(f"Usuario {sel_email} eliminado.")
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))
