from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter
from scipy.ndimage import gaussian_filter
from skimage.util import view_as_blocks


@dataclass
class VisualArtifacts:
    ela_image: Image.Image
    noise_image: Image.Image
    saturation_image: Image.Image
    edge_image: Image.Image
    histogram_png: bytes
    ghost_image: Image.Image
    metrics: Dict[str, Any]
    findings: List[str]


def load_rgb_image(path: str) -> Image.Image:
    img = Image.open(path).convert("RGB")
    return img


def compute_ela(image: Image.Image, quality: int = 90) -> Tuple[Image.Image, Dict[str, float]]:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality)
    buffer.seek(0)
    recompressed = Image.open(buffer)
    diff = ImageChops.difference(image, recompressed)

    extrema = diff.getextrema()
    max_diff = max(ex[1] for ex in extrema) or 1
    scale = 255.0 / max_diff
    ela_img = ImageEnhance.Brightness(diff).enhance(scale)

    arr = np.asarray(ela_img).astype(np.float32)
    metrics = {
        "ela_mean": float(arr.mean()),
        "ela_std": float(arr.std()),
        "ela_max": float(arr.max()),
    }
    return ela_img, metrics


def compute_noise_map(image: Image.Image) -> Tuple[Image.Image, Dict[str, float]]:
    gray = np.asarray(image.convert("L")).astype(np.float32)
    smooth = gaussian_filter(gray, sigma=1.2)
    residual = np.abs(gray - smooth)
    residual = residual / (residual.max() or 1) * 255.0
    residual_u8 = residual.astype(np.uint8)
    metrics = {
        "noise_mean": float(residual.mean()),
        "noise_std": float(residual.std()),
    }
    return Image.fromarray(residual_u8), metrics


def compute_saturation_map(image: Image.Image) -> Tuple[Image.Image, Dict[str, float]]:
    arr = np.asarray(image).astype(np.uint8)
    hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
    sat = hsv[:, :, 1]
    sat_img = Image.fromarray(sat)
    oversat_ratio = float((sat > 220).mean())
    metrics = {
        "saturation_mean": float(sat.mean()),
        "oversaturated_ratio": oversat_ratio,
    }
    return sat_img, metrics


def compute_edges(image: Image.Image) -> Image.Image:
    gray = np.asarray(image.convert("L"))
    edges = cv2.Canny(gray, 100, 200)
    return Image.fromarray(edges)


def compute_histogram_plot(image: Image.Image) -> bytes:
    arr = np.asarray(image)
    fig = plt.figure(figsize=(8, 4.5))
    ax = fig.add_subplot(111)
    for i, label in enumerate(["R", "G", "B"]):
        hist, bins = np.histogram(arr[:, :, i].ravel(), bins=256, range=(0, 255))
        ax.plot(bins[:-1], hist, label=label)
    ax.set_title("Histograma RGB")
    ax.set_xlabel("Valor de intensidad")
    ax.set_ylabel("Frecuencia")
    ax.legend()
    ax.grid(alpha=0.25)
    buffer = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png", dpi=150)
    plt.close(fig)
    return buffer.getvalue()


def compute_jpeg_ghost(image: Image.Image, quality: int = 75, block: int = 8) -> Tuple[Image.Image, Dict[str, float]]:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality)
    buffer.seek(0)
    recompressed = Image.open(buffer).convert("RGB")

    arr1 = np.asarray(image).astype(np.float32)
    arr2 = np.asarray(recompressed).astype(np.float32)
    delta = np.mean(np.abs(arr1 - arr2), axis=2)

    h, w = delta.shape
    h_trim = h - (h % block)
    w_trim = w - (w % block)
    trimmed = delta[:h_trim, :w_trim]

    if h_trim == 0 or w_trim == 0:
        ghost = (delta / (delta.max() or 1) * 255).astype(np.uint8)
        return Image.fromarray(ghost), {"ghost_block_std": float(delta.std()), "ghost_mean": float(delta.mean())}

    blocks = view_as_blocks(trimmed, block_shape=(block, block))
    block_means = blocks.mean(axis=(2, 3))
    upscaled = np.repeat(np.repeat(block_means, block, axis=0), block, axis=1)
    ghost = upscaled / (upscaled.max() or 1) * 255.0
    ghost_u8 = ghost.astype(np.uint8)
    return Image.fromarray(ghost_u8), {
        "ghost_block_std": float(block_means.std()),
        "ghost_mean": float(block_means.mean()),
    }


def build_visual_findings(metrics: Dict[str, Any]) -> List[str]:
    findings: List[str] = []

    if metrics.get("oversaturated_ratio", 0) > 0.15:
        findings.append(
            f"Alta proporción de píxeles con saturación extrema ({metrics['oversaturated_ratio']:.1%})."
        )

    if metrics.get("ela_std", 0) > 35:
        findings.append("ELA muestra dispersión elevada; hay variación fuerte en la compresión local.")

    if metrics.get("noise_std", 0) > 30:
        findings.append("El mapa de ruido presenta inconsistencia alta entre regiones.")

    if metrics.get("ghost_block_std", 0) > 8:
        findings.append("El mapa tipo JPEG Ghost sugiere bloques con respuesta desigual a recompresión.")

    if not findings:
        findings.append("No se observaron anomalías visuales fuertes con estas heurísticas iniciales.")

    return findings


def analyze_visuals(path: str) -> VisualArtifacts:
    image = load_rgb_image(path)
    ela_img, ela_metrics = compute_ela(image)
    noise_img, noise_metrics = compute_noise_map(image)
    sat_img, sat_metrics = compute_saturation_map(image)
    edge_img = compute_edges(image)
    hist_png = compute_histogram_plot(image)
    ghost_img, ghost_metrics = compute_jpeg_ghost(image)

    metrics: Dict[str, Any] = {}
    metrics.update(ela_metrics)
    metrics.update(noise_metrics)
    metrics.update(sat_metrics)
    metrics.update(ghost_metrics)
    findings = build_visual_findings(metrics)

    return VisualArtifacts(
        ela_image=ela_img,
        noise_image=noise_img,
        saturation_image=sat_img,
        edge_image=edge_img,
        histogram_png=hist_png,
        ghost_image=ghost_img,
        metrics=metrics,
        findings=findings,
    )
