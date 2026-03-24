from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

JPEG_MARKERS = {
    0xD8: "SOI",
    0xD9: "EOI",
    0xDA: "SOS",
    0xDB: "DQT",
    0xC0: "SOF0",
    0xC2: "SOF2",
    0xC4: "DHT",
    0xDD: "DRI",
    0xE0: "APP0",
    0xE1: "APP1",
    0xE2: "APP2",
    0xE3: "APP3",
    0xE4: "APP4",
    0xE5: "APP5",
    0xE6: "APP6",
    0xE7: "APP7",
    0xE8: "APP8",
    0xE9: "APP9",
    0xEA: "APP10",
    0xEB: "APP11",
    0xEC: "APP12",
    0xED: "APP13",
    0xEE: "APP14",
    0xEF: "APP15",
    0xFE: "COM",
}


def compute_hashes(path: str | Path) -> Dict[str, str]:
    data = Path(path).read_bytes()
    return {
        "md5": hashlib.md5(data).hexdigest(),
        "sha1": hashlib.sha1(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def parse_jpeg_segments(path: str | Path) -> List[Dict[str, Any]]:
    data = Path(path).read_bytes()
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return []

    segments: List[Dict[str, Any]] = [{"offset": 0, "marker": "SOI", "length": 0}]
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue

        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break

        marker_code = data[i]
        marker_name = JPEG_MARKERS.get(marker_code, f"MARKER_{marker_code:02X}")
        marker_offset = i - 1
        i += 1

        if marker_code in {0xD8, 0xD9}:
            segments.append({"offset": marker_offset, "marker": marker_name, "length": 0})
            if marker_code == 0xD9:
                break
            continue

        if marker_code == 0xDA:  # Start of Scan
            if i + 1 >= len(data):
                break
            length = int.from_bytes(data[i:i+2], "big")
            segments.append({"offset": marker_offset, "marker": marker_name, "length": length})
            i += length
            # After SOS, entropy-coded data continues until EOI; searching markers inside is unreliable.
            break

        if i + 1 >= len(data):
            break
        length = int.from_bytes(data[i:i+2], "big")
        segments.append({"offset": marker_offset, "marker": marker_name, "length": length})
        i += length

    return segments


def analyze_file_structure(path: str | Path) -> Dict[str, Any]:
    p = Path(path)
    hashes = compute_hashes(p)
    size_bytes = os.path.getsize(p)
    ext = p.suffix.lower()
    jpeg_segments = parse_jpeg_segments(p) if ext in {".jpg", ".jpeg"} else []

    flags: List[str] = []
    marker_names = [seg["marker"] for seg in jpeg_segments]
    app1_count = marker_names.count("APP1")
    app13_count = marker_names.count("APP13")
    app14_count = marker_names.count("APP14")

    if app13_count:
        flags.append("APP13 presente (a veces asociado a IPTC/Photoshop IRB).")
    if app14_count:
        flags.append("APP14 presente (marcador Adobe).")
    if app1_count > 1:
        flags.append("Se detectó más de un segmento APP1; puede indicar EXIF + XMP u otras inserciones.")
    if not jpeg_segments and ext in {".jpg", ".jpeg"}:
        flags.append("No fue posible parsear segmentos JPEG correctamente.")

    return {
        "path": str(p),
        "extension": ext,
        "size_bytes": size_bytes,
        "hashes": hashes,
        "jpeg_segments": jpeg_segments,
        "flags": flags,
    }


def summarize_structure(structure: Dict[str, Any]) -> List[str]:
    findings = list(structure.get("flags", []))
    if not findings:
        findings.append("No se observaron banderas estructurales fuertes en el contenedor del archivo.")
    return findings
