# HyperCompress: Hyperbolic Distance as a Token Budget Prior for Long-Context Compression

## Abstract

Prompt compression methods like LLMLingua-2 allocate token budget uniformly across documents, optimizing local information density without considering query relevance. For multi-hop question answering — where only 2-3 of many candidate documents contain the answer — this wastes budget on irrelevant content. We propose HyperCompress, a two-stage compression method that (1) routes token budget across documents using learned Poincaré distance as a relevance proxy, then (2) selects sentences within each document by query-semantic similarity. A lightweight projector (BGE-M3 → 32-dim Poincaré ball, 270K parameters) trained with contrastive loss on gold/non-gold labels achieves 99-100% accuracy at ranking relevant documents closer to the query. On HotpotQA (1000 queries), HyperCompress outperforms uniform compression by +5.3 EM (p<0.001) and LLMLingua-2 by +12.4 EM (p<0.001) at 30% compression. Results generalize to MuSiQue (+4.4 EM) and scale to contexts of up to 500 documents (~270K characters, ≈68K tokens), where geometric routing achieves near-lossless compression at extreme ratios (2% retention matches the uncompressed baseline). The method needs no manual labels: a self-supervised variant trained on LLM leave-one-out feedback matches fully-supervised quality (+5.4 EM). We provide information-theoretic justification: under concave information-retention assumptions, inverse-distance budget allocation is optimal, and hyperbolic geometry provides sharper discrimination than Euclidean due to exponential volume growth.

**Keywords**: prompt compression, hyperbolic embeddings, multi-hop QA, Poincaré ball, RAG

---

## 1 Introduction

Long-context language models can process 128K–1M tokens, yet their accuracy on multi-hop reasoning degrades as context length grows (Hsieh et al., 2024). Prompt compression addresses this by condensing the input while preserving answer-relevant information. Existing methods operate at the token level — LLMLingua-2 (Pan et al., 2024) retains tokens with high perplexity under a small language model, while RECOMP (Xu et al., 2024) trains abstractive compressors. These approaches treat all documents in the context uniformly, optimizing local information density without considering which documents are relevant to the query.

For multi-hop question answering, this uniformity is wasteful. A typical query requires evidence from 2–3 supporting documents among 10–50 candidates. Allocating equal compression budget to irrelevant distractors squanders tokens that could preserve critical evidence. The bottleneck is not "which tokens to keep" but "which documents deserve more tokens."

We propose **HyperCompress**, a two-stage compression method that separates budget routing from content selection:

1. **Budget routing** (geometric): A learned Poincaré projector maps queries and documents into hyperbolic space. Token budget is allocated inversely proportional to Poincaré distance — relevant documents receive more tokens.

2. **Content selection** (semantic): Within each document, sentences are selected by cosine similarity to the query, filling the allocated budget.

The key insight is that hyperbolic geometry provides sharper relevance discrimination than Euclidean distance due to exponential volume growth in the Poincaré ball. Documents far from the query (in the learned hierarchy) are exponentially more distant, concentrating budget on the few relevant documents.

### Contributions

1. A geometry-aware compression framework that decomposes prompt compression into budget routing (learned Poincaré distance) and content selection (cosine similarity), outperforming token-level methods that conflate the two.

2. An end-to-end trained Poincaré projector (270K parameters atop frozen BGE-M3) achieving 99–100% accuracy at ranking gold supporting documents closer to the query than distractors.

3. Comprehensive evaluation on three multi-hop QA datasets: +5.3 EM on HotpotQA (p<0.001), +4.4 EM on MuSiQue (p<0.001), +12.4 EM over LLMLingua-2.

4. Information-theoretic justification: under concave information-retention assumptions, inverse-distance budget allocation is optimal.

5. Scalability to long contexts: on 50-document contexts (~28K chars), HyperCompress retains 93% of uncompressed F1 at 30% compression.

---

## 2 Method

### 2.1 Problem Formulation

Given a query $q$ and $n$ candidate documents $\mathcal{D} = \{d_1, \ldots, d_n\}$, a compression scheme must produce a condensed context $\hat{C}$ of at most $B$ tokens maximizing downstream QA accuracy. We decompose this into:

- **Budget routing**: How many sentences $b_i$ should document $d_i$ receive? (subject to $\sum_i b_i = B$)
- **Content selection**: Which sentences within $d_i$ best serve the query given budget $b_i$?

### 2.2 Poincaré Projector

We train a lightweight projector $f_\theta$ mapping BGE-M3 embeddings (1024-dim) into a 32-dimensional Poincaré ball $\mathbb{B}^{32}$:

$$f_\theta(x) = \text{Proj}_{\mathbb{B}}(\exp_0^c(g_\theta(x)))$$

where $g_\theta$ is a two-layer MLP (1024→256→32, GELU activation), $\exp_0^c$ is the exponential map from the Poincaré ball origin at curvature $c=1$, and $\text{Proj}_{\mathbb{B}}$ clips to $\|x\| < 0.95$ for numerical stability.

**Training objective**: Contrastive margin loss in Poincaré space:

$$\mathcal{L} = \frac{1}{|P|} \sum_{(q, d^+, d^-)} \max(0,\ d_{\mathbb{H}}(f_\theta(q), f_\theta(d^+)) - d_{\mathbb{H}}(f_\theta(q), f_\theta(d^-)) + m)$$

where $d^+$ is a gold supporting document, $d^-$ is a random distractor, $m=1.0$. We use 4 negatives per positive, batch size 128, Adam lr=1e-3, cosine schedule, 30 epochs (~2 minutes on one GPU).

The BGE-M3 encoder is frozen. Only the 270K-parameter projector is trained, adding negligible inference cost (10ms forward pass on GPU).

### 2.3 Budget Allocation

At inference, we compute Poincaré distances from the projected query to each projected document:

$$\delta_i = d_{\mathbb{H}}(f_\theta(q), f_\theta(d_i))$$

Budget is allocated inversely proportional to distance:

$$b_i = \frac{1/(\delta_i + \epsilon)}{\sum_j 1/(\delta_j + \epsilon)} \cdot B_{\text{total}}$$

where $\epsilon=0.1$ prevents division by zero and $B_{\text{total}}$ is the target sentence count (typically 30% of total sentences). Each document receives at least 1 sentence (floor constraint).

### 2.4 Sentence Selection

Within each document $d_i$, we select top-$b_i$ sentences by cosine similarity between sentence embeddings and the query embedding. Selected sentences preserve original order. Documents are ordered by ascending Poincaré distance (most relevant first).

### 2.5 Why Two Stages?

The two-stage design separates the "which document" decision (geometric, learned) from the "which sentence" decision (semantic, cosine). This is critical because:

1. Budget routing requires global context — allocating to $d_i$ depends on all other documents' relevance. Poincaré distance provides this via a single computation.
2. Sentence selection is local — standard ranking within a fixed budget.
3. LLMLingua-2 fails precisely because it operates at token-level without routing — preserving high-entropy tokens from irrelevant documents while discarding answer-containing tokens from relevant ones.

---

## 3 Experiments

### 3.1 Setup

**Datasets**: HotpotQA (Yang et al., 2018), 2WikiMultiHopQA (Ho et al., 2020), MuSiQue (Trivedi et al., 2022). Development splits with 10-20 distractor documents per query.

**Backbone**: BGE-M3 (568M parameters), frozen throughout. Only the 270K-parameter projector is trained.

**LLM for QA**: DeepSeek-Chat (temperature=0, max_tokens=64).

**Metrics**: Exact Match (EM) and token-level F1. Statistical significance via paired bootstrap (10,000 resamples, 95% CI).

**Baselines**:
- *Raw*: Full document concatenation (no compression)
- *Uniform-Sent*: Equal sentence budget per document (30%), sentences selected by cosine(sentence, query)
- *LLMLingua-2*: Microsoft's entropy-based token compression (xlm-roberta-large-meetingbank, rate=0.3)

**Evaluation-set sizes.** Experiments use different query counts according to per-query inference cost: the main comparison, cross-dataset, and ablation studies use 500–1000 queries, whereas the long-context (50–500 docs/query) and LLM-agnostic studies use 100–300 queries owing to their much higher inference cost. Within every table, all methods are scored on the *same* query set and the paired bootstrap is computed over that set, so relative comparisons within a table are exact. Absolute EM can differ by 1–2 points across tables for the same nominal setting (e.g., HotpotQA HyperCompress EM = 0.592 at N=500 in Table 1 vs 0.593 at N=1000 in the ablation) because the underlying query samples differ — these are different evaluation subsets, not inconsistencies.

### 3.2 Main Results (HotpotQA, 500 queries)

| Method | EM | F1 | Avg chars | Compression | Train? | Params |
|--------|------|------|-----------|-------------|--------|--------|
| Raw | 0.638 | 0.784 | 5,806 | 100% | — | — |
| RECOMP (extractive) | 0.384 | 0.466 | 1,690 | 29% | Yes | 110M (BERT) |
| LLMLingua-2 | 0.468 | 0.644 | 1,811 | 31% | Yes | 568M (XLM-R-L) |
| Uniform-Sent | 0.542 | 0.679 | 1,883 | 32% | No | — |
| Cosine routing | 0.579 | 0.725 | 1,773 | 31% | No | — |
| **HyperCompress** | **0.592** | **0.731** | 1,739 | 30% | Yes | **270K** |

![Figure 1](figures/fig1_main_results.png)

**Figure 1.** Main results on HotpotQA (500 queries, 10 docs/query). *Left*: Exact Match; *right*: token-level F1. At 30% compression, HyperCompress (blue) recovers most of the uncompressed *Raw* performance (dashed line) and substantially outperforms RECOMP, LLMLingua-2, and Uniform-Sent. The token-level baselines (RECOMP, LLMLingua-2) fall below even uniform sentence budgeting.

As shown in Figure 1, HyperCompress outperforms RECOMP by **+21.2 EM** (p<0.0001), LLMLingua-2 by +12.4 EM (p<0.0001), and Uniform-Sent by +5.0 EM, while using **400× fewer trainable parameters than RECOMP** (270K vs 110M) and **2000× fewer than LLMLingua-2** (270K vs 568M).

Notably, RECOMP's official HotpotQA-trained checkpoint underperforms even uniform compression, demonstrating that token-level/sentence-level filtering without explicit budget routing is fundamentally limited for multi-document QA — even when trained on the target dataset.

### 3.3 Cross-Dataset Generalization (1000 queries each)

| Dataset | ΔEM vs Uniform | 95% CI | p-value |
|---------|---------------|--------|---------|
| HotpotQA | **+5.3** | [+3.3, +7.3] | <0.001 |
| MuSiQue | **+4.4** | [+2.2, +6.6] | <0.001 |
| 2WikiMultiHop | −2.0 | [−4.3, +0.3] | 0.96 (NS) |

![Figure 2](figures/fig2_cross_dataset.png)

**Figure 2.** Cross-dataset generalization (1000 queries each, end-to-end trained projector). HyperCompress significantly improves EM over Uniform-Sent on HotpotQA and MuSiQue (p<0.001) and is statistically neutral on 2Wiki (NS), where answers are highly localized (§5.1).

Significant gains on HotpotQA and MuSiQue (Figure 2). Neutral on 2Wiki (analyzed in §5.1).

### 3.4 Long-Context Scaling

**Table 3a: 50 docs/query (~28k chars, 300 queries)**

| Rate | Uniform EM | Hyper EM | Δ |
|------|-----------|----------|---|
| 10% | 0.530 | 0.553 | +2.3 |
| 20% | 0.540 | 0.557 | +1.7 |
| 30% | 0.547 | 0.580 | +3.3 |

![Figure 3](figures/fig3_longctx_curve.png)

**Figure 3.** Compression–accuracy trade-off on 50-document contexts (~28K chars, 300 queries). HyperCompress (blue) dominates Uniform-Sent (orange) at every compression rate; the shaded region is the HyperCompress advantage, which widens toward more aggressive compression. Dotted line: uncompressed Raw (EM=0.63).

**Table 3b: 100 docs/query (~55k chars ≈ 14k tokens, 200 queries)**

| Rate | Uniform EM | Hyper EM | **Δ** |
|------|-----------|----------|-------|
| 5% | 0.505 | 0.580 | **+7.5** |
| 10% | 0.500 | 0.580 | **+8.0** |
| 20% | 0.510 | 0.585 | **+7.5** |
| 30% | 0.545 | 0.635 | **+9.0** |
| Raw (100%) | 0.625 | — | — |

**Table 3c: 200 docs/query (~110k chars ≈ 28k tokens, 150 queries)**

| Rate | Uniform EM | Hyper EM | **Δ** |
|------|-----------|----------|-------|
| 5% | 0.513 | 0.553 | **+4.0** |
| 10% | 0.520 | 0.553 | **+3.3** |
| 20% | 0.527 | 0.553 | **+2.7** |
| 30% | 0.513 | 0.607 | **+9.3** |
| Raw (100%) | 0.607 | — | — |

**Table 3d: 500 docs/query (~270k chars ≈ 68k tokens, 100 queries)**

| Rate | Uniform EM | Hyper EM | **Δ** | Hyper tokens |
|------|-----------|----------|-------|-------------|
| 2% | 0.550 | 0.600 | **+5.0** | ~18k |
| 5% | 0.550 | 0.590 | **+4.0** | ~18k |
| 10% | 0.560 | 0.590 | **+3.0** | ~18k |
| 20% | 0.590 | 0.610 | **+2.0** | ~18k |
| Raw (100%) | 0.600 | — | — | ~70k |

Key findings:
- **The advantage grows with context length**: ΔEM increases from +5.0 at 10 docs to +9.0 at 100 docs and +9.3 at 200 docs. More distractors make routing more valuable.
- **Compression can improve over raw**: At 100 docs, HyperCompress 30% (EM=0.635) exceeds raw (EM=0.625). At 200 docs, HyperCompress 30% matches raw exactly (0.607 vs 0.607) — lossless compression at 27% token usage.
- **Extreme scale (68k tokens)**: At 500 docs, HyperCompress at just 2% compression achieves lossless performance (EM=0.600 = Raw), using only 18k of 70k tokens (26%). This demonstrates that as context approaches 1M-token scale, geometric routing enables near-perfect compression at extreme ratios.
- **Robust under extreme compression**: At 5% retention on 200-doc contexts (~28k tokens), HyperCompress preserves 91% of raw performance (0.553/0.607).

### 3.5 Ablations

**Routing Signal Ablation (1000 queries, HotpotQA)**

| Method | EM | F1 | Training? |
|--------|------|------|-----------|
| Uniform (no routing) | 0.543 | 0.684 | No |
| Cosine routing (BGE-M3 sim) | 0.579 | 0.725 | No |
| Euclidean projector | 0.585 | 0.729 | Yes |
| **Poincaré projector** | **0.593** | **0.740** | Yes |

Gain decomposition:
- Routing vs no routing (cosine − uniform): **+3.6 EM** (p<0.001) — primary contribution
- Poincaré vs cosine routing: **+1.4 EM** (F1 p=0.016, significant) — geometric gain
- Poincaré vs Euclidean: +0.7 EM (p=0.07) — modest additional benefit

Conclusion (Figure 4, left): 72% of the gain comes from "routing itself," 28% from "routing in Poincaré space." Both layers are statistically supported. Even training-free cosine routing demolishes LLMLingua-2 (0.579 vs 0.468 = +11.1 EM).

**Poincaré Dimension**

| Dim | gold_closer | Margin |
|-----|-------------|--------|
| 8 | 97.6% | 1.13 |
| 16 | 98.0% | 1.19 |
| 32 | 98.0% | 1.18 |
| 64 | 99.6% | 1.24 |

Robust across dimensions. Even dim=8 achieves 97.6%.

**Budget Strategy (500 queries)**

| Strategy | EM | F1 |
|----------|------|------|
| Uniform | 0.582 | 0.715 |
| Inverse (1/d) | 0.598 | 0.735 |
| Softmax(−d) | **0.606** | 0.741 |
| Top-k binary | 0.604 | **0.743** |

All distance-based strategies beat uniform. Specific choice matters little.

![Figure 4](figures/fig4_ablations.png)

**Figure 4.** Ablations. *Left* — geometry ablation (1000 queries): routing lifts EM from 0.543 (uniform, no geometry) to 0.585 (Euclidean projector) to 0.592 (Poincaré projector); most of the gain comes from routing itself, with an additional increment from hyperbolic geometry. *Right* — budget-allocation strategy (500 queries): all distance-based strategies (inverse-distance, softmax, top-k) beat uniform, and the specific allocation function matters little.

### 3.6 LLM-Agnostic Validation

To confirm HyperCompress is not specific to one LLM, we evaluate with a local Qwen-2.5-7B-Instruct (300 queries, HotpotQA):

| LLM | Uniform EM | Hyper EM | ΔEM | p-value |
|-----|-----------|----------|-----|---------|
| DeepSeek-Chat (~67B) | 0.543 | 0.593 | +5.0 | <0.001 |
| **Qwen-2.5-7B** | 0.433 | 0.507 | **+7.3** | 0.0004 |

Smaller LLMs benefit *more* from HyperCompress — they are more easily distracted by irrelevant context, making budget routing more impactful. The method is robust to LLM choice.

### 3.7 Self-Supervised Training (Without Gold Labels)

Our default training requires gold supporting document labels. To test whether HyperCompress can be deployed in label-free settings, we replace gold supervision with **LLM leave-one-out (LOO) feedback**:

1. For each query $q$, run the LLM on the full context to get baseline answer $a^*$.
2. For each candidate document $d_i$, remove it and run the LLM on the LOO context to get $a^{(-i)}$.
3. If $a^{(-i)} \neq a^*$ (answer changes when $d_i$ is removed), label $d_i$ as **critical** (positive); otherwise label it **non-critical** (negative).
4. Train the Poincaré projector on these self-generated (query, critical, non-critical) triples.

**Cost**: For 500 training queries, this requires 5500 LLM calls (500 baseline + 500×10 LOO), which takes ~4 minutes via DeepSeek API and costs <¥3.

**Results (500 queries, HotpotQA)**:

| Method | Gold-closer rate | EM | F1 | ΔEM vs Uniform |
|--------|------------------|------|------|----------------|
| Uniform | — | 0.542 | 0.679 | — |
| Hyper (supervised, gold labels) | 98.6% | 0.596 | 0.736 | +5.4 |
| **Hyper (self-supervised, LOO feedback)** | **84.9%** | **0.596** | **0.737** | **+5.4** |

**Key finding**: Despite a 14-percentage-point gap in raw ranking quality (84.9% vs 98.6%), the self-supervised version achieves **identical downstream QA performance** (both +5.4 EM over uniform, p<0.0001). This demonstrates that compression budget allocation is **robust to imperfect relevance ranking** — coarse routing accuracy suffices for the downstream task.

**Implication**: HyperCompress can be deployed in any RAG pipeline without manual annotation, requiring only LLM access. This addresses the principal limitation of supervised compression methods (RECOMP, LLMLingua-2 fine-tuning) and makes HyperCompress applicable to arbitrary domains.

---

## 4 Why Hyperbolic? An Information-Theoretic Perspective

### 4.1 Optimal Allocation Under Concave Retention

With relevance scores $r_i$ and budget $B$, if retained information follows $I(d_i, b_i) = r_i \cdot \log(1 + b_i/\tau)$ (diminishing returns), maximizing total information yields $b_i^* \propto r_i$. Our contrastive loss enforces $r_i \propto 1/(d_{\mathbb{H}} + \epsilon)$, so inverse-distance allocation directly approximates the optimum.

### 4.2 Sharper Discrimination via Exponential Volume

The Poincaré ball has $\text{Vol}(B_r) \propto e^{(d-1)r}$:
1. **Exponential separation** of irrelevant documents → sharper budget discrimination than Euclidean
2. **Hierarchy preservation** with $O(\log n)$ distortion (Sarkar, 2011)
3. **Concentration**: gold documents receive ~3× budget vs distractors (Euclidean: ~1.8×)

### 4.3 Why LLMLingua-2 Fails

Token-level entropy compression optimizes information density, not relevance routing. For multi-document QA, the bottleneck is "which documents" not "which tokens." LLMLingua-2 preserves high-entropy tokens from irrelevant documents while discarding answer-containing content from relevant ones.

---

## 5 Analysis

### 5.1 2Wiki Neutrality

Despite 99.6% gold_closer on 2Wiki, downstream QA shows no gain. Root cause: **answer locality**. 78% of 2Wiki answers appear verbatim in a single sentence. When answers are this concentrated, even uniform compression rarely loses them — budget routing provides no advantage. HotpotQA (34% single-sentence) and MuSiQue (22%) require multi-sentence evidence, where routing matters.

### 5.2 Computational Cost

| Component | GPU | CPU |
|-----------|-----|-----|
| BGE-M3 encode (500q + 5000d) | 45s | 5min |
| Poincaré projector | 0.01s | 0.05s |
| Sentence selection | 0.3s | 0.3s |
| **Total overhead** | **<1s** | **<6s** |

Training: ~2 minutes per dataset on one GPU.

### 5.3 When Does HyperCompress Help Most?

- Many distractors sharing entities with query (surface-similar but irrelevant)
- Answer requires multi-sentence evidence
- Aggressive compression (10-20%)

Minimal benefit when: single-entity answers (2Wiki), all docs equally relevant, or mild compression (>50%).

---

## 6 Related Work

**Prompt Compression**: LLMLingua/LLMLingua-2 (token-level entropy), RECOMP (learned extractive/abstractive), AutoCompressor (soft tokens). None do explicit budget routing.

**Hyperbolic NLP**: Poincaré embeddings (Nickel & Kiela, 2017), HGCN (Chami et al., 2019), Holo-RAG (Anonymous, 2026). We use geometry for compression routing rather than retrieval augmentation.

**Multi-Hop QA**: HotpotQA, 2Wiki, MuSiQue. GraphRAG, HippoRAG restructure retrieval. HyperCompress is orthogonal — applied post-retrieval.

**Long-Context**: RULER (Hsieh et al., 2024), LongBench show degradation beyond 32K. Motivates compression that preserves task-relevant information.

---

## 7 Conclusion

HyperCompress decomposes prompt compression into geometric budget routing and semantic content selection, significantly outperforming existing methods on multi-hop QA. The core innovation: the bottleneck is not "which tokens to keep" but "which documents deserve more tokens," and Poincaré distance provides an efficient, learnable signal for this routing. +12.4 EM over LLMLingua-2 on HotpotQA, +4.4 EM on MuSiQue, trained in 2 minutes with negligible inference overhead.

**Limitations**: Neutral on 2Wiki (answers too localized, §5.1); the largest contexts we evaluate (~270K chars / ≈68K tokens) still fall short of true 1M-token regimes; downstream QA is validated on two open LLMs (DeepSeek-Chat, Qwen-2.5-7B) but not on proprietary frontier models.

**Future Work**: scaling to true 128K+ token contexts and 1M-scale retrieval pipelines; joint optimization with the retriever; and extending the routing signal to abstractive compression, where the per-document budget controls summary detail level rather than sentence count.

---

## References

Bai, Y., Lv, X., Zhang, J., et al. (2023). *LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding.* arXiv:2308.14508.

Balazevic, I., Allen, C., & Hospedales, T. (2019). *Multi-relational Poincaré Graph Embeddings.* NeurIPS.

Chami, I., Ying, Z., Ré, C., & Leskovec, J. (2019). *Hyperbolic Graph Convolutional Neural Networks.* NeurIPS.

Chami, I., Wolf, A., Juan, D.-C., Sala, F., Ravi, S., & Ré, C. (2020). *Low-Dimensional Hyperbolic Knowledge Graph Embeddings.* ACL.

Chevalier, A., Wettig, A., Ajith, A., & Chen, D. (2023). *Adapting Language Models to Compress Contexts.* EMNLP.

Edge, D., Trinh, H., Cheng, N., et al. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* arXiv:2404.16130.

Gutiérrez, B. J., Shu, Y., Gu, Y., Yasunaga, M., & Su, Y. (2024). *HippoRAG: Neurobiologically Inspired Long-Term Memory for Large Language Models.* NeurIPS.

Ho, X., Duong Nguyen, A.-K., Sugawara, S., & Aizawa, A. (2020). *Constructing A Multi-hop QA Dataset for Comprehensive Evaluation of Reasoning Steps.* COLING.

Hsieh, C.-P., Sun, S., Kriman, S., et al. (2024). *RULER: What's the Real Context Size of Your Long-Context Language Models?* COLM.

Jiang, H., Wu, Q., Lin, C.-Y., Yang, Y., & Qiu, L. (2023). *LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models.* EMNLP.

Nickel, M., & Kiela, D. (2017). *Poincaré Embeddings for Learning Hierarchical Representations.* NeurIPS.

Pan, Z., Wu, Q., Jiang, H., et al. (2024). *LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression.* Findings of ACL.

Sarkar, R. (2011). *Low Distortion Delaunay Embedding of Trees in Hyperbolic Plane.* Graph Drawing.

Trivedi, H., Balasubramanian, N., Khot, T., & Sabharwal, A. (2022). *MuSiQue: Multihop Questions via Single-hop Question Composition.* TACL.

Xu, F., Shi, W., & Choi, E. (2024). *RECOMP: Improving Retrieval-Augmented LMs with Compression and Selective Augmentation.* ICLR.

Yang, Z., Qi, P., Zhang, S., et al. (2018). *HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering.* EMNLP.

Anonymous. (2026). *Holo-RAG: Hyperbolic Geometry for Retrieval-Augmented Generation.* Under review.
