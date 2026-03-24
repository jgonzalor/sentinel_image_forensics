from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List


def heuristic_score(metadata_findings: List[str], structure_findings: List[str], visual_findings: List[str]) -> Dict[str, Any]:
    score = 0
    reasons: List[str] = []

    for item in metadata_findings:
        lowered = item.lower()
        if "software" in lowered or "modificación" in lowered or "gps" in lowered:
            score += 10
            reasons.append(item)

    for item in structure_findings:
        lowered = item.lower()
        if "app13" in lowered or "adobe" in lowered or "más de un segmento app1" in lowered:
            score += 10
            reasons.append(item)

    for item in visual_findings:
        lowered = item.lower()
        if "alta" in lowered or "elevada" in lowered or "inconsistencia" in lowered or "desigual" in lowered:
            score += 15
            reasons.append(item)

    score = min(score, 100)
    if score < 20:
        level = "bajo"
    elif score < 45:
        level = "moderado"
    else:
        level = "alto"

    return {"score": score, "nivel": level, "razones": reasons[:8]}


def build_case_report(
    filename: str,
    pillow_meta: Dict[str, Any],
    exiftool_meta: Dict[str, Any] | None,
    structure: Dict[str, Any],
    visual_metrics: Dict[str, Any],
    metadata_findings: List[str],
    structure_findings: List[str],
    visual_findings: List[str],
) -> Dict[str, Any]:
    risk = heuristic_score(metadata_findings, structure_findings, visual_findings)
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "filename": filename,
        "summary": {
            "nota": "Este resultado es orientativo y no sustituye una pericial formal.",
            "riesgo_indiciario": risk,
        },
        "metadata": {
            "pillow": pillow_meta,
            "exiftool": exiftool_meta,
            "hallazgos": metadata_findings,
        },
        "structure": {
            "details": structure,
            "hallazgos": structure_findings,
        },
        "visual": {
            "metrics": visual_metrics,
            "hallazgos": visual_findings,
        },
    }
    return report


def to_pretty_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)
