"""Extracción estructurada desde imágenes usando Gemini Vision API (Structured Outputs)."""

from __future__ import annotations

import os
from typing import Literal

from pydantic import BaseModel, Field


class ItemVenta(BaseModel):
    producto_raw: str = Field(description="Nombre exacto del producto tal como aparece en la imagen")
    cantidad: float = Field(description="Cantidad de unidades vendidas (solo mayores a 0)")
    total_usd: float | None = Field(default=None, description="Monto total en USD si aparece en la imagen")
    precio_unit_usd: float | None = Field(default=None, description="Precio unitario en USD si aparece entre paréntesis")


class CierreExtraido(BaseModel):
    origen: Literal["google_sheets", "sistema_administrativo"]
    fecha: str | None = Field(default=None, description="Fecha en formato YYYY-MM-DD si es visible")
    turno: str | None = Field(default=None, description="Horario o turno si es visible, ej. '3:00 a 11:00'")
    responsable: str | None = Field(default=None, description="Nombre del responsable si aparece")
    tasa_cambio: float | None = Field(default=None, description="Tasa de cambio Bs/USD si es visible")
    pago_movil_bs: float | None = Field(default=None, description="Total pago móvil en bolívares")
    efectivo_bs: float | None = Field(default=None, description="Total efectivo en bolívares")
    divisa_usd: float | None = Field(default=None, description="Total en divisas USD")
    fondo_caja_bs: float | None = Field(default=None, description="Fondo de caja en bolívares")
    fondo_caja_usd: float | None = Field(default=None, description="Fondo de caja en USD")
    total_unidades_reportado: float | None = Field(default=None, description="Total de unidades al pie del reporte")
    total_usd_reportado: float | None = Field(default=None, description="Total en USD al pie del reporte")
    items: list[ItemVenta] = Field(default_factory=list)


def validar_cierre(cierre: CierreExtraido) -> tuple[bool, str]:
    """Valida matemáticamente la suma de ítems contra los totales reportados."""
    suma_cant = round(sum(i.cantidad for i in cierre.items), 2)
    suma_usd = round(sum((i.total_usd or 0.0) for i in cierre.items), 2)
    errores: list[str] = []

    if cierre.total_unidades_reportado is not None and abs(suma_cant - cierre.total_unidades_reportado) > 0.01:
        errores.append(f"unidades {suma_cant:g} ≠ {cierre.total_unidades_reportado:g}")
    if (
        cierre.total_usd_reportado is not None
        and any(i.total_usd is not None for i in cierre.items)
        and abs(suma_usd - cierre.total_usd_reportado) > 0.02
    ):
        errores.append(f"USD ${suma_usd:.2f} ≠ ${cierre.total_usd_reportado:.2f}")

    if not errores:
        return True, "OK"
    return False, "REVISAR: " + "; ".join(errores)


def extraer_cierre_de_bytes(
    image_bytes: bytes,
    mime_type: str,
    origen_esperado: Literal["google_sheets", "sistema_administrativo"],
    api_key: str | None = None,
    model: str | None = None,
) -> CierreExtraido:
    """Envía una imagen a Gemini Vision y devuelve el cierre estructurado."""
    from google import genai
    from google.genai import types

    resolved_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not resolved_key:
        raise ValueError("Falta GEMINI_API_KEY. Configúrala en la barra lateral o en el archivo .env.")

    resolved_model = (model or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash").strip()
    client = genai.Client(api_key=resolved_key)

    instruccion_extra = (
        "Es una matriz de Excel/Google Sheets fotografiada de un monitor. Lee la fila de totales "
        "(generalmente resaltada en amarillo) junto con su encabezado de producto y precio entre paréntesis. "
        "Extrae también HORA/turno, RESPONSABLE, TASA, FONDO DE CAJA, TOTAL PAGO MOVIL, TOTAL BS. EFECTIVO y TOTAL DIVISA."
        if origen_esperado == "google_sheets"
        else "Es un reporte tabular 'Resumen de Ventas Productos' del sistema administrativo. "
        "Extrae cada fila (Descripcion, Cantidad, Total $), la fecha (YYYY-MM-DD) y los totales finales al pie."
    )

    prompt = f"""
Analiza esta imagen de cierre de ventas ({origen_esperado}) de un comercio de perros calientes.
{instruccion_extra}

Reglas estrictas:
- Incluye SOLO productos con cantidad > 0.
- En español los números pueden usar coma como separador decimal (ej. '18,70' -> 18.70) y punto para miles.
- Si un número o texto NO se lee con certeza por estar borroso o pequeño, devuelve null (no inventes dígitos).
- Devuelve `origen` exactamente como "{origen_esperado}".
"""

    response = client.models.generate_content(
        model=resolved_model,
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/jpeg"),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CierreExtraido,
            temperature=0,
        ),
    )
    return CierreExtraido.model_validate_json(response.text)


def demo_cierre_sistema_2026_12_29() -> CierreExtraido:
    """Datos reales extraídos del reporte Resumen de Ventas Productos (2026-12-29) para pruebas sin API key."""
    return CierreExtraido(
        origen="sistema_administrativo",
        fecha="2026-12-29",
        total_unidades_reportado=151.0,
        total_usd_reportado=449.30,
        items=[
            ItemVenta(producto_raw="AGUA", cantidad=7, total_usd=11.90, precio_unit_usd=1.70),
            ItemVenta(producto_raw="AGUA SABORIZADA", cantidad=11, total_usd=18.70, precio_unit_usd=1.70),
            ItemVenta(producto_raw="ALEMANA", cantidad=1, total_usd=5.00, precio_unit_usd=5.00),
            ItemVenta(producto_raw="CHORIPAN", cantidad=5, total_usd=22.50, precio_unit_usd=4.50),
            ItemVenta(producto_raw="ESPECIAL DEL DIA", cantidad=1, total_usd=9.00, precio_unit_usd=9.00),
            ItemVenta(producto_raw="ESPECIALISH", cantidad=14, total_usd=63.00, precio_unit_usd=4.50),
            ItemVenta(producto_raw="NESTEA", cantidad=8, total_usd=20.00, precio_unit_usd=2.50),
            ItemVenta(producto_raw="PERRISH", cantidad=69, total_usd=207.00, precio_unit_usd=3.00),
            ItemVenta(producto_raw="PERRISH JALAPEÑO", cantidad=1, total_usd=4.50, precio_unit_usd=4.50),
            ItemVenta(producto_raw="POLACA", cantidad=3, total_usd=15.00, precio_unit_usd=5.00),
            ItemVenta(producto_raw="PROMO 2 PERRISH ESPECIALES", cantidad=3, total_usd=24.00, precio_unit_usd=8.00),
            ItemVenta(producto_raw="QUESO AMARILLO", cantidad=7, total_usd=7.00, precio_unit_usd=1.00),
            ItemVenta(producto_raw="REFRESCO BOTELLA", cantidad=11, total_usd=18.70, precio_unit_usd=1.70),
            ItemVenta(producto_raw="REFRESCO LATA", cantidad=8, total_usd=16.00, precio_unit_usd=2.00),
            ItemVenta(producto_raw="TODDY", cantidad=2, total_usd=7.00, precio_unit_usd=3.50),
        ],
    )
