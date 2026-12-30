"""Catálogo maestro, equivalencias de nombres (alias) y recetas (BOM) para costeo."""

from __future__ import annotations

import pandas as pd

DEFAULT_CATALOGO: list[dict] = [
    {
        "sku": "SKU_PERRISH",
        "nombre_canonico": "Perrish (Perro Clásico)",
        "alias_sheets": "PERRO DE|PERRO|PERRISH",
        "alias_sistema": "PERRISH",
        "categoria": "Perros",
        "precio_usd": 3.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_POLACA",
        "nombre_canonico": "Salchicha Polaca",
        "alias_sheets": "S. POLACA|POLACA",
        "alias_sistema": "POLACA",
        "categoria": "Perros",
        "precio_usd": 5.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_ALEMANA",
        "nombre_canonico": "Salchicha Alemana",
        "alias_sheets": "S. ALEMANA|ALEMANA",
        "alias_sistema": "ALEMANA",
        "categoria": "Perros",
        "precio_usd": 5.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_TOCINETA",
        "nombre_canonico": "Tocineta",
        "alias_sheets": "S. TOCINETA|TOCINETA",
        "alias_sistema": "TOCINETA",
        "categoria": "Perros",
        "precio_usd": 5.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_PICANTE",
        "nombre_canonico": "Picante",
        "alias_sheets": "S. PICANTE|PICANTE",
        "alias_sistema": "PICANTE",
        "categoria": "Perros",
        "precio_usd": 5.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_ESPECIALISH",
        "nombre_canonico": "Especialish",
        "alias_sheets": "ESPECIALISH",
        "alias_sistema": "ESPECIALISH",
        "categoria": "Perros",
        "precio_usd": 4.50,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_CHORIPAN",
        "nombre_canonico": "Choripán",
        "alias_sheets": "CHORIZO AJO|CHORIZO AHUMADO|CHORIPAN",
        "alias_sistema": "CHORIPAN",
        "categoria": "Perros",
        "precio_usd": 4.50,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_JALAPENO",
        "nombre_canonico": "Perrish Jalapeño",
        "alias_sheets": "JALAPEÑO|JALAPENO|JALAPEÑOS",
        "alias_sistema": "PERRISH JALAPEÑO|PERRISH JALAPENO",
        "categoria": "Perros",
        "precio_usd": 4.50,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_ESPECIAL_DIA",
        "nombre_canonico": "Especial del Día",
        "alias_sheets": "ESPECIAL DEL DIA",
        "alias_sistema": "ESPECIAL DEL DIA",
        "categoria": "Promos",
        "precio_usd": 9.00,
        "es_combo": True,
        "activo": True,
    },
    {
        "sku": "SKU_PROMO_2_ESP",
        "nombre_canonico": "Promo 2 Perrish Especiales",
        "alias_sheets": "PROMO 2 PERRISH ESPECIALES",
        "alias_sistema": "PROMO 2 PERRISH ESPECIALES",
        "categoria": "Promos",
        "precio_usd": 8.00,
        "es_combo": True,
        "activo": True,
    },
    {
        "sku": "SKU_QUESO_AMARILLO",
        "nombre_canonico": "Extra Queso Amarillo",
        "alias_sheets": "QUESO AMARILLO",
        "alias_sistema": "QUESO AMARILLO",
        "categoria": "Extras",
        "precio_usd": 1.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_AGUA",
        "nombre_canonico": "Agua Mineral",
        "alias_sheets": "AGUA M/S|AGUA",
        "alias_sistema": "AGUA",
        "categoria": "Bebidas",
        "precio_usd": 1.70,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_AGUA_SABOR",
        "nombre_canonico": "Agua Saborizada",
        "alias_sheets": "AGUA SABORIZADA",
        "alias_sistema": "AGUA SABORIZADA",
        "categoria": "Bebidas",
        "precio_usd": 1.70,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_REF_BOTELLA",
        "nombre_canonico": "Refresco Botella",
        "alias_sheets": "REFRESCO BOTELLA",
        "alias_sistema": "REFRESCO BOTELLA",
        "categoria": "Bebidas",
        "precio_usd": 1.70,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_REF_LATA",
        "nombre_canonico": "Refresco / Malta Lata",
        "alias_sheets": "REFRESCO Y MALTA LATA|REFRESCO LATA",
        "alias_sistema": "REFRESCO LATA",
        "categoria": "Bebidas",
        "precio_usd": 2.00,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_NESTEA",
        "nombre_canonico": "Nestea",
        "alias_sheets": "NESTEA",
        "alias_sistema": "NESTEA",
        "categoria": "Bebidas",
        "precio_usd": 2.50,
        "es_combo": False,
        "activo": True,
    },
    {
        "sku": "SKU_TODDY",
        "nombre_canonico": "Toddy",
        "alias_sheets": "TODDY",
        "alias_sistema": "TODDY",
        "categoria": "Bebidas",
        "precio_usd": 3.50,
        "es_combo": False,
        "activo": True,
    },
]

# Recetas referenciales (edítalas con tus costos reales de compra desde la interfaz web)
DEFAULT_RECETAS: list[dict] = [
    {"sku_producto": "SKU_PERRISH", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_PERRISH", "sku_insumo": "INS_SALCH_CLASICA", "nombre_insumo": "Salchicha clásica", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.45},
    {"sku_producto": "SKU_PERRISH", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_POLACA", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_POLACA", "sku_insumo": "INS_SALCH_POLACA", "nombre_insumo": "Salchicha polaca", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 1.10},
    {"sku_producto": "SKU_POLACA", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_ALEMANA", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_ALEMANA", "sku_insumo": "INS_SALCH_ALEMANA", "nombre_insumo": "Salchicha alemana", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 1.10},
    {"sku_producto": "SKU_ALEMANA", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_CHORIPAN", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_CHORIPAN", "sku_insumo": "INS_CHORIZO", "nombre_insumo": "Chorizo", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 1.00},
    {"sku_producto": "SKU_CHORIPAN", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_ESPECIALISH", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_ESPECIALISH", "sku_insumo": "INS_SALCH_ESPECIAL", "nombre_insumo": "Salchicha especial", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.90},
    {"sku_producto": "SKU_ESPECIALISH", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_JALAPENO", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_JALAPENO", "sku_insumo": "INS_SALCH_ESPECIAL", "nombre_insumo": "Salchicha especial", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.90},
    {"sku_producto": "SKU_JALAPENO", "sku_insumo": "INS_JALAPENO", "nombre_insumo": "Porción jalapeño", "cantidad_por_venta": 1.0, "unidad": "porc", "costo_unitario_usd": 0.20},
    {"sku_producto": "SKU_JALAPENO", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_PROMO_2_ESP", "sku_insumo": "INS_PAN_PERRO", "nombre_insumo": "Pan de perro", "cantidad_por_venta": 2.0, "unidad": "und", "costo_unitario_usd": 0.25},
    {"sku_producto": "SKU_PROMO_2_ESP", "sku_insumo": "INS_SALCH_ESPECIAL", "nombre_insumo": "Salchicha especial", "cantidad_por_venta": 2.0, "unidad": "und", "costo_unitario_usd": 0.90},
    {"sku_producto": "SKU_PROMO_2_ESP", "sku_insumo": "INS_EMPAQUE_PERRO", "nombre_insumo": "Empaque / servilleta", "cantidad_por_venta": 2.0, "unidad": "und", "costo_unitario_usd": 0.12},
    {"sku_producto": "SKU_QUESO_AMARILLO", "sku_insumo": "INS_QUESO_AMARILLO", "nombre_insumo": "Porción queso amarillo", "cantidad_por_venta": 1.0, "unidad": "porc", "costo_unitario_usd": 0.30},
    {"sku_producto": "SKU_AGUA", "sku_insumo": "INS_AGUA", "nombre_insumo": "Agua mineral (und)", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.55},
    {"sku_producto": "SKU_AGUA_SABOR", "sku_insumo": "INS_AGUA_SABOR", "nombre_insumo": "Agua saborizada (und)", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.65},
    {"sku_producto": "SKU_REF_BOTELLA", "sku_insumo": "INS_REF_BOTELLA", "nombre_insumo": "Refresco botella (und)", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.75},
    {"sku_producto": "SKU_REF_LATA", "sku_insumo": "INS_REF_LATA", "nombre_insumo": "Refresco/Malta lata (und)", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.90},
    {"sku_producto": "SKU_NESTEA", "sku_insumo": "INS_NESTEA", "nombre_insumo": "Nestea (vaso/sobre)", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.60},
    {"sku_producto": "SKU_TODDY", "sku_insumo": "INS_TODDY", "nombre_insumo": "Toddy (vaso)", "cantidad_por_venta": 1.0, "unidad": "und", "costo_unitario_usd": 0.95},
]


def normalize_text(text: str) -> str:
    """Normaliza espacios y mayúsculas para comparar alias."""
    return " ".join(str(text).strip().upper().split())


def build_alias_lookup(catalogo_df: pd.DataFrame) -> dict[str, dict]:
    """Construye un diccionario alias_normalizado -> fila del catálogo."""
    lookup: dict[str, dict] = {}
    for _, row in catalogo_df.iterrows():
        record = row.to_dict()
        sku = str(row.get("sku", "")).strip()
        if not sku:
            continue
        lookup[normalize_text(sku)] = record
        nombre = row.get("nombre_canonico", "")
        if pd.notna(nombre) and str(nombre).strip():
            lookup[normalize_text(nombre)] = record
        for col in ("alias_sheets", "alias_sistema"):
            raw = row.get(col, "")
            if pd.notna(raw) and str(raw).strip():
                for part in str(raw).split("|"):
                    norm = normalize_text(part)
                    if norm:
                        lookup[norm] = record
    return lookup


def map_product_to_sku(producto_raw: str, alias_lookup: dict[str, dict]) -> tuple[str, float | None]:
    """Devuelve (sku, precio_unitario_catalogo) o ('SIN_MAPEAR::NOMBRE', None)."""
    norm = normalize_text(producto_raw)
    if norm in alias_lookup:
        rec = alias_lookup[norm]
        price = rec.get("precio_usd")
        return str(rec["sku"]), float(price) if pd.notna(price) else None
    return f"SIN_MAPEAR::{norm}", None
