# 🌭 Cierres & Costos · Perros Calientes

Aplicación web en **Streamlit** para convertir el par de imágenes de cierre de turno (**Google Sheets / Excel** + **Sistema Administrativo**) en una hoja de cálculo normalizada (`data/cierres_maestro.xlsx`) lista para alimentar tu aplicación contable, financiera y de inventario.

## Estructura del proyecto

- `app.py` — Interfaz web con 4 pestañas:
  - **Procesar Cierre**: carga de las 2 imágenes, extracción con Gemini Vision, revisión/edición manual, validación matemática y guardado.
  - **Resumen & Costos**: KPIs de ventas, costo de inventario (COGS), margen bruto estimado y consumo por insumo.
  - **Catálogo & Recetas**: edición de alias entre sistemas y recetas (BOM) para desincorporación de inventario.
  - **Tablas & Exportar**: vista previa y descarga de las 5 pestañas en `.xlsx` o `.csv`.
- `extractor.py` — Esquemas Pydantic, llamada estructurada a Gemini Vision (`gemini-2.5-flash` / `gemini-2.5-pro`) y validación matemática.
- `catalog.py` — Catálogo inicial, diccionario de alias (`S. POLACA` ↔ `POLACA`, `PERRO DE` ↔ `PERRISH`, etc.) y recetas referenciales.
- `storage.py` — Persistencia en Excel con 5 pestañas normalizadas (`Catalogo_Productos`, `Recetas_Insumos`, `Cierres_Cabecera`, `Ventas_Detalle`, `Salidas_Inventario`).

## Instalación y ejecución local

```bash
cd cierres_perros
python -m venv .venv
source .venv/bin/activate   # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # Coloca tu GEMINI_API_KEY
streamlit run app.py
```

## Probar sin API Key

En la pestaña **Procesar Cierre**, pulsa **`🧪 Cargar ejemplo real (Sistema · 2026-12-29)`** para probar todo el flujo de validación, guardado, costeo y exportación con los datos reales de tu reporte `Resumen de Ventas Productos`.
