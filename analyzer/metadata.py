from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import ExifTags, Image


def _safe_str(value: Any) -> str:
    try:
        return str(value)
    except Exception:
        return repr(value)


def extract_pillow_metadata(image_path: str | Path) -> Dict[str, Any]:
    """Extract basic metadata available through Pillow."""
    image_path = str(image_path)
    result: Dict[str, Any] = {
        "format": None,
        "mode": None,
        "size": None,
        "info": {},
        "exif": {},
        "warnings": [],
    }

    with Image.open(image_path) as img:
        result["format"] = img.format
        result["mode"] = img.mode
        result["size"] = {"width": img.width, "height": img.height}
        result["info"] = {k: _safe_str(v) for k, v in img.info.items()}

        exif_raw = {}
        try:
            exif_raw = img.getexif() or {}
        except Exception as exc:
            result["warnings"].append(f"No fue posible leer EXIF con Pillow: {exc}")

        exif_decoded = {}
        for tag_id, value in dict(exif_raw).items():
            tag_name = ExifTags.TAGS.get(tag_id, f"TAG_{tag_id}")
            exif_decoded[tag_name] = _safe_str(value)
        result["exif"] = exif_decoded

        if not exif_decoded:
            result["warnings"].append("La imagen no expone EXIF vía Pillow o los metadatos fueron eliminados.")

    return result


def extract_exiftool_metadata(image_path: str | Path) -> Tuple[Dict[str, Any] | None, str | None]:
    """Use exiftool if available for deeper metadata extraction."""
    exiftool = shutil.which("exiftool")
    if not exiftool:
        return None, "ExifTool no está instalado en PATH; se omite extracción profunda."

    try:
        completed = subprocess.run(
            [exiftool, "-j", str(image_path)],
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(completed.stdout)
        if isinstance(payload, list) and payload:
            return payload[0], None
        return None, "ExifTool no devolvió datos utilizables."
    except Exception as exc:
        return None, f"ExifTool falló: {exc}"


def build_metadata_findings(pillow_meta: Dict[str, Any], exiftool_meta: Dict[str, Any] | None) -> List[str]:
    findings: List[str] = []

    exif = pillow_meta.get("exif", {}) or {}
    info = pillow_meta.get("info", {}) or {}

    software = exif.get("Software") or (exiftool_meta or {}).get("Software")
    if software:
        findings.append(f"Campo 'Software' presente: {software}")

    modify_date = (exiftool_meta or {}).get("ModifyDate") or exif.get("DateTime")
    create_date = (exiftool_meta or {}).get("CreateDate") or exif.get("DateTimeOriginal")
    if modify_date and create_date and modify_date != create_date:
        findings.append(
            f"La fecha de modificación difiere de la fecha de creación/original ({create_date} vs {modify_date})."
        )

    gps_present = any("GPS" in key for key in exif.keys()) or any(
        "GPS" in key for key in (exiftool_meta or {}).keys()
    )
    if gps_present:
        findings.append("Se detectaron datos GPS o referencias geográficas embebidas.")

    adobe = info.get("adobe") or (exiftool_meta or {}).get("Adobe")
    if adobe:
        findings.append("La estructura del archivo indica presencia de marcadores/atributos Adobe.")

    if not findings:
        findings.append("No se encontraron banderas concluyentes en metadatos; eso no prueba autenticidad.")

    return findings
