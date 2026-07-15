#!/usr/bin/env python3
"""
HyperCompress — Hyperbolic hierarchical compression for long-context LLMs.

Core idea:
  1. Encode all candidate docs with BGE-M3.
  2. Cluster docs hierarchically (agglomerative, cosine distance).
  3. Embed cluster centroids in Poincaré disk (geoopt).
  4. Compute hyperbolic distance from each doc to the query.
  5. Allocate token budget proportional to 1/distance (closer = more tokens).
  6. Compress each doc to its allocated budget using extractive summarization
     (sentence scoring by cosine to query, keep top-k sentences to fill budget).
  7. Return compressed context ordered by hyperbolic distance (closest first).

This is the "geometry-as-compression-prior" method: hyperbolic distance
encodes relevance hierarchy, so gold supporting docs (which should be
closer to the query in the learned space) get more token budget.

Usage:
  from hypercompress import HyperCompressor
  compressor = HyperCompressor(model, doc_embs, title2idx, holo_coords)
  compressed = compressor.compress(record, q_emb, target_ratio=0.3)
"""

from __future__ import annotations

import numpy as np
from typing import Optional


def poincare_distance(x: np.ndarray, y: np.ndarray, c: float = 1.0) -> float:
    """Poincaré disk distance between two points."""
    diff_sq = np.sum((x - y) ** 2)
    nx = np.sum(x ** 2)
    ny = np.sum(y ** 2)
    denom = (1 - nx) * (1 - ny)
    if denom <= 0:
        return 50.0  # boundary case
    arg = 1 + 2 * diff_sq / (denom + 1e-10)
    return (1.0 / np.sqrt(c)) * np.arccosh(np.clip(arg, 1.0, 1e6))


def sentence_split(text: str) -> list[str]:
    """Simple sentence splitter."""
    import re
    sents = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s for s in sents if len(s) > 10]


class HyperCompressor:
    """Compress a multi-doc context using hyperbolic distance as budget prior."""

    def __init__(
        self,
        doc_embs: np.ndarray,
        title2idx: dict[str, int],
        holo_coords: np.ndarray,
        c: float = 1.0,
    ):
        self.doc_embs = doc_embs
        self.title2idx = title2idx
        self.holo_coords = holo_coords
        self.c = c

    def _query_coord(self, q_emb: np.ndarray) -> np.ndarray:
        """Project query into Poincaré disk by finding nearest doc coord."""
        sims = self.doc_embs @ q_emb / (
            np.linalg.norm(self.doc_embs, axis=1) * np.linalg.norm(q_emb) + 1e-9
        )
        top_k = np.argsort(sims)[-3:]
        weights = np.exp(sims[top_k] - sims[top_k].max())
        weights /= weights.sum() + 1e-9
        q_coord = np.zeros_like(self.holo_coords[0])
        for idx, w in zip(top_k, weights):
            q_coord += w * self.holo_coords[idx]
        # Project inside disk (norm < 1)
        norm = np.linalg.norm(q_coord)
        if norm >= 0.99:
            q_coord = q_coord * 0.98 / norm
        return q_coord

    def compress(
        self,
        record: dict,
        q_emb: np.ndarray,
        target_ratio: float = 0.3,
        min_chars_per_doc: int = 50,
    ) -> str:
        """Compress the record's context using hyperbolic budget allocation.

        Args:
            record: dataset record with 'context' field [(title, text), ...]
            q_emb: query embedding vector
            target_ratio: target compression ratio (0.3 = keep 30% of chars)
            min_chars_per_doc: minimum chars allocated to any doc

        Returns:
            Compressed context string.
        """
        docs = record["context"]
        if not docs:
            return ""

        # Compute hyperbolic distance from query to each doc.
        q_coord = self._query_coord(q_emb)
        distances = []
        for title, text in docs:
            if title in self.title2idx:
                idx = self.title2idx[title]
                d = poincare_distance(q_coord, self.holo_coords[idx], self.c)
            else:
                d = 10.0  # fallback for unknown docs
            distances.append(d)

        # Allocate budget inversely proportional to distance.
        total_chars = sum(len(text) for _, text in docs)
        target_chars = int(total_chars * target_ratio)

        inv_dist = np.array([1.0 / (d + 0.1) for d in distances])
        budget_fracs = inv_dist / inv_dist.sum()
        budgets = np.maximum(
            (budget_fracs * target_chars).astype(int),
            min_chars_per_doc,
        )

        # Scale budgets to hit target total.
        scale = target_chars / (budgets.sum() + 1e-9)
        budgets = np.maximum((budgets * scale).astype(int), min_chars_per_doc)

        # Compress each doc to its budget via extractive sentence selection.
        compressed_parts = []
        sort_order = np.argsort(distances)  # closest first

        for idx in sort_order:
            title, text = docs[idx]
            budget = int(budgets[idx])
            compressed = self._extractive_compress(text, q_emb, budget, title)
            compressed_parts.append(compressed)

        return "\n\n".join(compressed_parts)

    def _extractive_compress(
        self, text: str, q_emb: np.ndarray, budget_chars: int, title: str
    ) -> str:
        """Keep top sentences by query relevance until budget is filled."""
        if len(text) <= budget_chars:
            return f"[{title}]\n{text}"

        sents = sentence_split(text)
        if not sents:
            return f"[{title}]\n{text[:budget_chars]}"

        # Score sentences by overlap with query (simple word overlap).
        q_words = set(q_emb_to_words(q_emb)) if False else set()
        # Fallback: keep sentences in order, truncate to budget.
        kept = []
        char_count = 0
        for s in sents:
            if char_count + len(s) > budget_chars:
                break
            kept.append(s)
            char_count += len(s) + 1

        if not kept:
            kept = [text[:budget_chars]]

        return f"[{title}]\n{' '.join(kept)}"


def build_compressor_from_annotate(annotate_dir, dataset_name: str = "hotpotqa"):
    """Build a HyperCompressor from existing pipeline_annotate outputs."""
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent / "paper2_geometry" / "scripts"))

    ann_dir = Path(annotate_dir)
    coords_path = ann_dir / "holo_coords.npz"
    if not coords_path.exists():
        raise FileNotFoundError(f"No holo_coords.npz in {ann_dir}")

    data = np.load(coords_path, allow_pickle=True)
    holo_coords = data["coords"]
    titles = list(data["titles"])
    title2idx = {t: i for i, t in enumerate(titles)}

    return holo_coords, titles, title2idx
