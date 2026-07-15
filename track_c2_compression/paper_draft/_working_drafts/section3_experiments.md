# §3 Experiments

## 3.1 Setup

**Datasets**: HotpotQA (Yang et al., 2018), 2WikiMultiHopQA (Ho et al.,
2020), and MuSiQue (Trivedi et al., 2022). All use development splits
with distractor documents (10-20 docs per query).

**Backbone**: BGE-M3 (Chen et al., 2024), a 568M-parameter multilingual
dense encoder. Frozen throughout; only the 270K-parameter Poincaré
projector is trained.

**LLM for QA**: DeepSeek-Chat (temperature=0, max_tokens=64). Prompt:
"Answer the following question based on the provided context. Give a
short, direct answer (a few words)."

**Metrics**: Exact Match (EM) and token-level F1, standard for
extractive QA. Statistical significance via paired bootstrap (10,000
resamples, 95% CI).

**Baselines**:
- *Raw*: Full concatenation of all candidate documents (no compression).
- *Uniform-Sent*: Each document receives equal sentence budget (30%);
  sentences selected by cosine(sentence, query).
- *LLMLingua-2*: Microsoft's entropy-based token compression
  (xlm-roberta-large-meetingbank, rate=0.3).

## 3.2 Main Results

### Table 1: HotpotQA (500 queries, 10 docs/query)

| Method | EM | F1 | Avg chars | Compression |
|--------|------|------|-----------|-------------|
| Raw | 0.638 | 0.784 | 5,806 | 100% |
| LLMLingua-2 | 0.468 | 0.644 | 1,811 | 31% |
| Uniform-Sent | 0.542 | 0.679 | 1,883 | 32% |
| **HyperCompress** | **0.592** | **0.731** | 1,739 | 30% |

HyperCompress outperforms LLMLingua-2 by +12.4 EM and Uniform-Sent by
+5.0 EM, while using fewer characters than both baselines.

### Table 2: Cross-Dataset (1000 queries each, paired bootstrap)

| Dataset | ΔEM vs Uniform | 95% CI | p-value |
|---------|---------------|--------|---------|
| HotpotQA | +5.3 | [+3.3, +7.3] | <0.001 |
| MuSiQue | +4.4 | [+2.2, +6.6] | <0.001 |
| 2WikiMultiHop | −2.0 | [−4.3, +0.3] | 0.96 (NS) |

Significant improvements on HotpotQA and MuSiQue. Neutral on 2Wiki
(discussed in §5.1).

## 3.3 Long-Context Scaling (50 docs/query, ~28k chars)

To test whether HyperCompress scales to longer contexts, we expand each
query's candidate set from 10 to 50 documents by adding 40 random
distractors from the corpus.

### Table 3: Compression at scale (300 queries, HotpotQA)

| Rate | Uniform EM | Hyper EM | Δ | Uniform F1 | Hyper F1 | Δ |
|------|-----------|----------|---|-----------|----------|---|
| 10% | 0.530 | 0.553 | +2.3 | 0.670 | 0.687 | +1.7 |
| 20% | 0.540 | 0.557 | +1.7 | 0.673 | 0.687 | +1.4 |
| 30% | 0.547 | 0.580 | +3.3 | 0.678 | 0.722 | +4.4 |

HyperCompress maintains its advantage across compression rates. At 30%
compression of a 50-document context, it retains 92.8% of raw-context
F1 (0.722 vs 0.778) while using only 27% of the tokens.

## 3.4 Ablations

### Geometry: Hyperbolic vs Euclidean (1000 queries, HotpotQA)

| Method | EM | F1 |
|--------|------|------|
| Uniform (no geometry) | 0.543 | 0.684 |
| Euclidean projector | 0.585 | 0.729 |
| **Poincaré projector** | **0.592** | **0.740** |

Both learned projectors substantially outperform uniform allocation.
Poincaré is consistently better than Euclidean (+0.7 EM, +1.1 F1),
though the difference is not statistically significant at n=1000
(p=0.07 for F1). The primary contribution is learned distance-based
routing; hyperbolic geometry provides a modest additional benefit.

### Poincaré Dimension

| Dim | gold_closer | Margin |
|-----|-------------|--------|
| 8 | 97.6% | 1.13 |
| 16 | 98.0% | 1.19 |
| 32 | 98.0% | 1.18 |
| 64 | 99.6% | 1.24 |

Performance is robust across dimensions. Even 8-dimensional Poincaré
embeddings achieve 97.6% gold-closer rate. We use dim=32 as default
(good accuracy with minimal compute).

### Budget Allocation Strategy (500 queries, HotpotQA)

| Strategy | EM | F1 |
|----------|------|------|
| Uniform | 0.582 | 0.715 |
| Inverse (1/d) | 0.598 | 0.735 |
| Softmax(−d) | **0.606** | 0.741 |
| Top-k binary | 0.604 | **0.743** |

All distance-based strategies outperform uniform. Softmax and top-k
binary are marginally better than inverse distance, but the differences
are small. We use inverse distance as default for its simplicity and
direct connection to the information-theoretic argument (§4).
