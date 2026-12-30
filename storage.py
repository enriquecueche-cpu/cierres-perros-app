"""Persistencia en Excel (.xlsx) con las 5 pestañas normalizadas y cálculo de salidas de inventario."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd

from catalog import DEFAULT_CATALOGO, DEFAULT_RECETAS

DATA_DIR = Path(__file__).parent / "data"
DEFAULT_DB_PATH = DATA_DIR / "cierres_maestro.xlsx"

CABECERA_COLS = [
    "id_cierre",
    "fecha",
    "turno",
    "responsable",
    "origen",
    "tasa_cambio",
    "total_unidades",
    "total_usd_items",
    "total_usd_reportado",
    "pago_movil_bs",
    "efectivo_bs",
    "divisa_usd",
    "fondo_caja_bs",
    "fondo_caja_usd",
    "estado_validacion",
]

DETALLE_COLS = [
    "id_cierre",
    "fecha",
    "turno",
    "origen",
    "producto_raw",
    "sku",
    "cantidad",
    "total_usd",
]

SALIDAS_COLS = [
    "id_cierre",
    "fecha",
    "turno",
    "origen",
    "sku_producto",
    "sku_insumo",
    "nombre_insumo",
    "cantidad_desincorporada",
    "unidad",
    "costo_unitario_usd",
    "costo_total_usd",
]


def compute_salidas_inventario(ventas_df: pd.DataFrame, recetas_df: pd.DataFrame) -> pd.DataFrame:
    """Cruza Ventas_Detalle con Recetas_Insumos para generar la bitácora de costos desincorporados."""
    if ventas_df.empty or recetas_df.empty:
        return pd.DataFrame(columns=SALIDAS_COLS)

    v = ventas_df.copy()
    r = recetas_df.copy()
    v["sku"] = v["sku"].astype(str).str.strip()
    v["cantidad"] = pd.to_numeric(v["cantidad"], errors="coerce").fillna(0.0)
    r["sku_producto"] = r["sku_producto"].astype(str).str.strip()
    r["cantidad_por_venta"] = pd.to_numeric(r["cantidad_por_venta"], errors="coerce").fillna(0.0)
    r["costo_unitario_usd"] = pd.to_numeric(r["costo_unitario_usd"], errors="coerce").fillna(0.0)

    merged = v.merge(r, left_on="sku", right_on="sku_producto", how="inner")
    if merged.empty:
        return pd.DataFrame(columns=SALIDAS_COLS)

    merged["cantidad_desincorporada"] = (merged["cantidad"] * merged["cantidad_por_venta"]).round(4)
    merged["costo_total_usd"] = (merged["cantidad_desincorporada"] * merged["costo_unitario_usd"]).round(4)
    return merged[SALIDAS_COLS].reset_index(drop=True)


def save_workbook_dict(sheets: dict[str, pd.DataFrame], path: Path = DEFAULT_DB_PATH) -> None:
    """Guarda las 5 pestañas en el libro maestro .xlsx."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name in (
            "Catalogo_Productos",
            "Recetas_Insumos",
            "Cierres_Cabecera",
            "Ventas_Detalle",
            "Salidas_Inventario",
        ):
            sheets[name].to_excel(writer, sheet_name=name, index=False)


def workbook_to_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Serializa el libro maestro a bytes para descarga directa desde Streamlit."""
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name in (
            "Catalogo_Productos",
            "Recetas_Insumos",
            "Cierres_Cabecera",
            "Ventas_Detalle",
            "Salidas_Inventario",
        ):
            sheets[name].to_excel(writer, sheet_name=name, index=False)
    buf.seek(0)
    return buf.getvalue()


def load_workbook_dict(path: Path = DEFAULT_DB_PATH) -> dict[str, pd.DataFrame]:
    """Carga el libro maestro; si no existe, lo crea con el catálogo y recetas iniciales."""
    if not path.exists():
        sheets = {
            "Catalogo_Productos": pd.DataFrame(DEFAULT_CATALOGO),
            "Recetas_Insumos": pd.DataFrame(DEFAULT_RECETAS),
            "Cierres_Cabecera": pd.DataFrame(columns=CABECERA_COLS),
            "Ventas_Detalle": pd.DataFrame(columns=DETALLE_COLS),
            "Salidas_Inventario": pd.DataFrame(columns=SALIDAS_COLS),
        }
        save_workbook_dict(sheets, path)
        return sheets

    xl = pd.ExcelFile(path)
    def _read(name: str, default_rows: list[dict] | None = None, cols: list[str] | None = None) -> pd.DataFrame:
        if name in xl.sheet_names:
            df = pd.read_excel(xl, sheet_name=name)
            return df
        if default_rows is not None:
            return pd.DataFrame(default_rows)
        return pd.DataFrame(columns=cols or [])

    catalogo = _read("Catalogo_Productos", default_rows=DEFAULT_CATALOGO)
    recetas = _read("Recetas_Insumos", default_rows=DEFAULT_RECETAS)
    cabecera = _read("Cierres_Cabecera", cols=CABECERA_COLS)
    detalle = _read("Ventas_Detalle", cols=DETALLE_COLS)
    salidas = compute_salidas_inventario(detalle, recetas)

    return {
        "Catalogo_Productos": catalogo,
        "Recetas_Insumos": recetas,
        "Cierres_Cabecera": cabecera,
        "Ventas_Detalle": detalle,
        "Salidas_Inventario": salidas,
    }


def upsert_cierre(
    sheets: dict[str, pd.DataFrame],
    cabecera_row: dict,
    detalles_rows: list[dict],
    path: Path = DEFAULT_DB_PATH,
) -> dict[str, pd.DataFrame]:
    """Inserta o reemplaza un cierre (por id_cierre) y recalcula Salidas_Inventario."""
    id_cierre = cabecera_row["id_cierre"]

    cab = sheets["Cierres_Cabecera"].copy()
    if not cab.empty and "id_cierre" in cab.columns:
        cab = cab[cab["id_cierre"] != id_cierre]
    cab = pd.concat([cab, pd.DataFrame([cabecera_row])], ignore_index=True)

    det = sheets["Ventas_Detalle"].copy()
    if not det.empty and "id_cierre" in det.columns:
        det = det[det["id_cierre"] != id_cierre]
    if detalles_rows:
        det = pd.concat([det, pd.DataFrame(detalles_rows)], ignore_index=True)

    salidas = compute_salidas_inventario(det, sheets["Recetas_Insumos"])

    updated = {
        "Catalogo_Productos": sheets["Catalogo_Productos"],
        "Recetas_Insumos": sheets["Recetas_Insumos"],
        "Cierres_Cabecera": cab,
        "Ventas_Detalle": det,
        "Salidas_Inventario": salidas,
    }
    save_workbook_dict(updated, path)
    return updated
