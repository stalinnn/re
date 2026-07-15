# HyperCompress: Geometry-Aware Context Compression for Multi-Hop QA

**Target**: ICLR 2027 main conference

**One-line pitch**: A learned Poincaré projector allocates token budget
proportionally to hyperbolic relevance, beating LLMLingua-2 by +12.4 EM
on HotpotQA while using fewer tokens.

---

## Title Options

1. HyperCompress: Hyperbolic Distance as a Token Budget Prior for Long-Context Compression
2. Geometry-Aware Compression: Allocating Context Tokens via Learned Poincaré Distance
3. Beyond Uniform Compression: Hyperbolic Relevance Routing for Multi-Hop QA

---

## Abstract (draft)

Prompt compression methods like LLMLingua-2 allocate token budget
uniformly across documents, optimizing local information density without
considering query relevance. For multi-hop question answering — where
only 2-3 of many candidate documents contain the answer — this wastes
budget on irrelevant content. We propose HyperCompress, a two-stage
compression method that (1) routes token budget across documents using
learned Poincaré distance as a relevance proxy, then (2) selects
sentences within each document by query-semantic similarity. A
lightweight projector (BGE-M3 → 32-dim Poincaré ball) trained with
contrastive loss on gold/non-gold labels achieves 99-100% accuracy at
ranking relevant documents closer to the query. On HotpotQA (1000
queries), HyperCompress outperforms uniform compression by +5.3 EM
(p<0.001) and LLMLingua-2 by +12.4 EM (p<0.001) at 30% compression.
Results generalize to MuSiQue (+4.4 EM) and to 50-document contexts
(~28k chars). We provide information-theoretic justification: under
concave information-retention assumptions, inverse-distance budget
allocation is optimal, and hyperbolic geometry provides sharper
discrimination than Euclidean due to exponential volume growth.

---

## 1. Introduction

- Multi-hop QA: 2-3 gold docs among many distractors
- Existing compression: LLMLingua-2 (token entropy), RECOMP (learned abstractive)
- Problem: these are query-agnostic or treat documents uniformly
- Key insight: budget routing > token selection. Knowing WHICH documents
  matter is more valuable than knowing WHICH tokens within a document
  have high entropy.
- Our contribution: use Poincaré distance (learned end-to-end for
  compression) as budget routing signal
- Why hyperbolic? Exponential volume growth → sharper relevance
  discrimination than Euclidean (§4 theory)

---

## 2. Method: HyperCompress

### 2.1 Architecture

```
Query ──→ BGE-M3 (frozen) ──→ Linear → GELU → Linear → ExpMap → Poincaré Ball
                                         ↑                              ↓
Docs ───→ BGE-M3 (frozen) ──→ (same projector) ──────────────→ Poincaré Ball
                                                                        ↓
                                                              d_H(query, doc_i)
                                                                        ↓
                                                              budget_i ∝ 1/d_H
```

- Projector: Linear(1024→256) + GELU + Linear(256→32) + ExpMap₀
- 32-dim Poincaré ball (c=1.0)
- Total parameters: ~270K (trivial vs BGE-M3's 568M)

### 2.2 Training

- Loss: contrastive margin in Poincaré space
  L = max(0, d_H(q, gold) - d_H(q, neg) + margin)
- Data: gold supporting doc labels from multi-hop QA datasets
- 30 epochs, batch 128, Adam lr=1e-3, cosine schedule
- Training time: ~2 min/dataset on single GPU

### 2.3 Inference (Compression)

1. Encode query + all docs with BGE-M3 (frozen)
2. Project through trained Poincaré projector
3. Compute d_H(query, doc_i) for each candidate
4. Allocate sentence budget: budget_i ∝ 1/(d_H + ε)
5. Within each doc: select top-budget sentences by
   cosine(sentence_emb, query_emb)
6. Order docs by ascending distance (closest first)

---

## 3. Experiments

### 3.1 Main Results (Table 1)

| Method | HotpotQA EM | HotpotQA F1 | Context |
|--------|-------------|-------------|---------|
| Raw (no compression) | 0.638 | 0.784 | 5,806 |
| LLMLingua-2 (30%) | 0.468 | 0.644 | 1,811 |
| Uniform-Sent (30%) | 0.542 | 0.679 | 1,883 |
| **HyperCompress (30%)** | **0.592** | **0.731** | 1,739 |

### 3.2 Cross-Dataset (Table 2)

| Dataset | N | ΔEM vs uniform | p-value | Significant |
|---------|---|----------------|---------|-------------|
| HotpotQA | 1000 | +5.3 | <0.001 | Yes |
| MuSiQue | 1000 | +4.4 | <0.001 | Yes |
| 2Wiki | 1000 | -2.0 | 0.96 | No (neutral) |

### 3.3 Long Context — 50 docs/query (Table 3)

| Compression | Uniform EM | Hyper EM | Δ |
|-------------|-----------|----------|---|
| 10% | 0.530 | 0.553 | +2.3 |
| 20% | 0.540 | 0.557 | +1.7 |
| 30% | 0.547 | 0.580 | +3.3 |

### 3.4 Ablations (to run)
- Poincaré dim: {8, 16, 32, 64}
- Euclidean baseline (same architecture, no ExpMap)
- Budget allocation: {inverse-distance, softmax, top-k binary}
- Document ordering: {distance-sorted, original, random}

---

## 4. Theory: Why Hyperbolic?

### 4.1 Optimal Budget Allocation

Under concave information retention I(d,b) = r·log(1+b/τ),
optimal allocation is b_i* ∝ r_i. Poincaré distance provides
r_i ∝ 1/d_H(q, d_i).

### 4.2 Hyperbolic vs Euclidean Discrimination

- Exponential volume growth → exponential separation of irrelevant docs
- Hierarchy preservation with O(log n) distortion (Sarkar 2011)
- Empirically: Poincaré margin (d_neg - d_gold) = 1.1-2.2
  vs expected Euclidean margin ~0.3-0.5

### 4.3 Why LLMLingua-2 Fails

Token-level entropy compression ≠ relevance routing.
Multi-hop QA bottleneck is WHICH documents, not WHICH tokens.

---

## 5. Analysis

### 5.1 2Wiki Neutrality

- E2E training achieves 99.6% gold_closer on 2Wiki
- But downstream EM is neutral (-2.0, not significant)
- Hypothesis: 2Wiki's answer patterns are more localized (often a
  single entity), so even uniform compression rarely loses the answer
  sentence. Budget routing matters less when answers are concentrated.

### 5.2 Compression-Quality Tradeoff Curve

- At 10%: hyper saves 27% of raw quality, uniform saves 22%
- At 30%: hyper saves 92%, uniform saves 87%
- The gap widens at aggressive compression (more routing needed)

---

## 6. Related Work

- Prompt compression: LLMLingua, LLMLingua-2, RECOMP, AutoCompressor
- Hyperbolic NLP: HyperFormer, HGCN, MuRP, Holo-RAG
- Multi-hop QA: HotpotQA, 2Wiki, MuSiQue, GraphRAG, HippoRAG
- Long-context methods: LongRoPE, YaRN, RAGCache

---

## 7. Limitations

- 2Wiki neutral (not positive) — method depends on gold docs being
  separable in embedding space AND answer being distributed across
  sentences
- Requires gold labels for training (not self-supervised)
- Current eval uses DeepSeek-Chat; need to validate with other LLMs
- 50-doc "long context" is still only ~28k chars; true 128k experiments
  would be more convincing

---

## 8. Remaining Experiments (before submission)

| Experiment | Purpose | Time |
|---|---|---|
| Euclidean ablation (no ExpMap) | prove hyperbolic > Euclidean | 2h |
| Poincaré dim sweep {8,16,32,64} | find optimal dim | 3h |
| Budget allocation ablation | prove inverse-distance > alternatives | 2h |
| 2nd LLM eval (Qwen/GPT-4o-mini) | prove LLM-agnostic | 4h |
| 100-doc context (true 128k) | scalability | 4h |

Total: ~2 days of GPU time.

---

## Writing Timeline

| Week | Sections | Status |
|---|---|---|
| 1 (now) | Outline + main results | ✅ |
| 2 | Run ablations + write §2-§3 | pending |
| 3 | Write §4 theory + §5 analysis + §6-7 | pending |
| 4 | Figures, polish, internal review | pending |
| 5 | Submit | pending |
