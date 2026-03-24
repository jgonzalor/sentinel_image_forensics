# Sentinel Image Forensics — Streamlit Ready

Aplicación en **Streamlit** para triage forense de imágenes.

## Qué hace

- Extrae **metadatos** básicos con Pillow.
- Usa **ExifTool** si está disponible para metadatos más profundos.
- Analiza **estructura del archivo** y segmentos JPEG.
- Genera visualizaciones heurísticas:
  - **ELA (Error Level Analysis)**
  - **Mapa de ruido**
  - **Mapa de saturación**
  - **Bordes**
  - **JPEG Ghost** heurístico
  - **Histograma RGB**
- Produce un **reporte JSON** descargable.

## Importante

Esta app es un **MVP orientativo**. No reconstruye el historial exacto de edición de una imagen ni sustituye una pericial formal. Su objetivo es mostrar **indicios técnicos**.

## Estructura

```text
sentinel_image_forensics_streamlit_ready/
├─ app.py
├─ requirements.txt
├─ packages.txt
├─ .streamlit/
│  └─ config.toml
└─ analyzer/
```

## Ejecutar localmente

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

## Desplegar en Streamlit Community Cloud

1. Descomprime esta carpeta.
2. Súbela a un repositorio de GitHub.
3. En Streamlit Community Cloud selecciona ese repo.
4. Usa `app.py` como archivo principal.

`requirements.txt` instala dependencias Python y `packages.txt` instala **ExifTool** en la nube.

## Siguientes mejoras recomendadas

- Detección real de **copy-move forgery**.
- Lectura más profunda de **XMP / IPTC / ICC**.
- Comparación entre **imagen original vs sospechosa**.
- Exportación a **PDF pericial**.
- Procesamiento por lote y **bitácora de cadena de custodia**.
