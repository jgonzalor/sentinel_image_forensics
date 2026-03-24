from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
from PIL import Image

try:
    import streamlit as st
except Exception as exc:  # pragma: no cover
    raise SystemExit(
        "Streamlit no está instalado. Ejecuta: pip install -r requirements.txt"
    ) from exc

from analyzer.metadata import (
    build_metadata_findings,
    extract_exiftool_metadata,
    extract_pillow_metadata,
)
from analyzer.reporting import build_case_report, to_pretty_json
from analyzer.structure import analyze_file_structure, summarize_structure
from analyzer.visual import analyze_visuals


st.set_page_config(
    page_title="Sentinel Image Forensics MVP",
    page_icon="🖼️",
    layout="wide",
)


st.title("🖼️ Sentinel Image Forensics MVP")
st.caption(
    "MVP local para triage forense de imágenes: metadatos, estructura del archivo y señales visuales de posible edición."
)

with st.expander("Qué hace esta app"):
    st.markdown(
        """
        - Extrae **metadatos** básicos (Pillow) y profundos si detecta **ExifTool** en PATH.
        - Analiza **estructura del archivo** y segmentos JPEG (APP1, APP13, APP14, etc.).
        - Genera **ELA**, **mapa de ruido**, **saturación**, **bordes** y un mapa tipo **JPEG Ghost**.
        - Produce un **resumen indiciario** y un **reporte JSON** descargable.

        **Importante:** el resultado es orientativo. No reconstruye el historial exacto de ediciones y no sustituye una pericial formal.
        """
    )

uploaded = st.file_uploader(
    "Carga una imagen (jpg, jpeg, png, tif, tiff, webp)",
    type=["jpg", "jpeg", "png", "tif", "tiff", "webp"],
)

if uploaded is None:
    st.info("Sube una imagen para iniciar el análisis.")
    st.stop()

suffix = Path(uploaded.name).suffix.lower() or ".img"
with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
    tmp.write(uploaded.getbuffer())
    temp_path = tmp.name

col1, col2 = st.columns([1.2, 1])
with col1:
    st.subheader("Imagen original")
    st.image(Image.open(temp_path), use_container_width=True)
with col2:
    st.subheader("Archivo")
    st.write(f"**Nombre:** {uploaded.name}")
    st.write(f"**Tamaño:** {uploaded.size:,} bytes")
    st.write(f"**Tipo reportado:** {uploaded.type or 'No disponible'}")

with st.spinner("Analizando imagen..."):
    pillow_meta = extract_pillow_metadata(temp_path)
    exiftool_meta, exiftool_warning = extract_exiftool_metadata(temp_path)
    metadata_findings = build_metadata_findings(pillow_meta, exiftool_meta)

    structure = analyze_file_structure(temp_path)
    structure_findings = summarize_structure(structure)

    visual = analyze_visuals(temp_path)

    report = build_case_report(
        filename=uploaded.name,
        pillow_meta=pillow_meta,
        exiftool_meta=exiftool_meta,
        structure=structure,
        visual_metrics=visual.metrics,
        metadata_findings=metadata_findings,
        structure_findings=structure_findings,
        visual_findings=visual.findings,
    )

summary = report["summary"]["riesgo_indiciario"]
score = summary["score"]
level = summary["nivel"]

st.markdown("---")
metric_a, metric_b, metric_c = st.columns(3)
metric_a.metric("Riesgo indiciario", f"{score}/100")
metric_b.metric("Nivel", level.upper())
metric_c.metric("Hallazgos clave", len(summary["razones"]))

if exiftool_warning:
    st.warning(exiftool_warning)

with st.expander("Resumen ejecutivo", expanded=True):
    st.markdown(report["summary"]["nota"])
    for item in summary["razones"] or ["Sin hallazgos fuertes con estas heurísticas iniciales."]:
        st.write(f"- {item}")


tab1, tab2, tab3, tab4 = st.tabs(["Metadatos", "Estructura", "Visual", "Reporte"])

with tab1:
    st.subheader("Hallazgos de metadatos")
    for item in metadata_findings:
        st.write(f"- {item}")

    st.markdown("#### Metadatos básicos (Pillow)")
    st.json(pillow_meta, expanded=False)

    st.markdown("#### Metadatos profundos (ExifTool)")
    if exiftool_meta:
        st.json(exiftool_meta, expanded=False)
    else:
        st.info("ExifTool no devolvió datos o no está instalado.")

with tab2:
    st.subheader("Hallazgos estructurales")
    for item in structure_findings:
        st.write(f"- {item}")

    st.markdown("#### Hashes")
    hash_df = pd.DataFrame(
        [{"algoritmo": k, "valor": v} for k, v in structure["hashes"].items()]
    )
    st.dataframe(hash_df, use_container_width=True, hide_index=True)

    st.markdown("#### Segmentos JPEG")
    if structure["jpeg_segments"]:
        seg_df = pd.DataFrame(structure["jpeg_segments"])
        st.dataframe(seg_df, use_container_width=True, hide_index=True)
    else:
        st.info("No hay segmentos JPEG disponibles para este archivo o formato.")

with tab3:
    st.subheader("Hallazgos visuales")
    for item in visual.findings:
        st.write(f"- {item}")

    metrics_df = pd.DataFrame(
        [{"métrica": k, "valor": v} for k, v in visual.metrics.items()]
    )
    st.dataframe(metrics_df, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### ELA")
        st.image(visual.ela_image, use_container_width=True)
        st.markdown("#### Mapa de ruido")
        st.image(visual.noise_image, use_container_width=True)
        st.markdown("#### Mapa de saturación")
        st.image(visual.saturation_image, use_container_width=True)
    with c2:
        st.markdown("#### Bordes")
        st.image(visual.edge_image, use_container_width=True)
        st.markdown("#### JPEG Ghost (heurístico)")
        st.image(visual.ghost_image, use_container_width=True)
        st.markdown("#### Histograma RGB")
        st.image(visual.histogram_png, use_container_width=True)

with tab4:
    st.subheader("Reporte JSON")
    report_json = to_pretty_json(report)
    st.code(report_json, language="json")
    st.download_button(
        "Descargar reporte JSON",
        data=report_json.encode("utf-8"),
        file_name=f"{Path(uploaded.name).stem}_forensics_report.json",
        mime="application/json",
    )

st.markdown("---")
st.caption(
    "Inspirado en técnicas presentes en Sherloq, CodeRafay Forensic-Image-Analysis-Toolkit, imageforensics y ExifTool."
)
