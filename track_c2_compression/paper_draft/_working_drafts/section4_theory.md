# §4 Why Hyperbolic? An Information-Theoretic Perspective

## 4.1 Optimal Budget Allocation Under Concave Retention

Consider $n$ documents with relevance scores $r_i = P(\text{useful} |
d_i, q)$ and a total sentence budget $B$. If the information retained
from document $d_i$ when allocated $b_i$ sentences follows a concave
function $I(d_i, b_i) = r_i \cdot \log(1 + b_i / \tau)$ (diminishing
returns with uniform document complexity $\tau$), then maximizing total
retained information $\sum_i I(d_i, b_i)$ subject to $\sum_i b_i = B$
yields via Lagrange multipliers:

$$b_i^* \propto r_i$$

That is, the optimal allocation assigns budget proportional to
relevance. The question becomes: how to estimate $r_i$ efficiently?

## 4.2 Poincaré Distance as Relevance Proxy

We train a projector such that $r_i \propto 1 / (d_{\mathbb{H}}(q,
d_i) + \epsilon)$. Our contrastive loss directly enforces this: gold
documents (high $r_i$) are pushed closer to the query than distractors
(low $r_i$) in Poincaré space. The resulting allocation $b_i \propto
1/d_{\mathbb{H}}$ is therefore a direct approximation of the
information-theoretically optimal $b_i^* \propto r_i$.

## 4.3 Why Hyperbolic Geometry Provides Sharper Discrimination

The Poincaré ball has exponentially growing volume near its boundary:
$\text{Vol}(B_r) \propto e^{(d-1)r}$ in $d$ dimensions. This means:

1. **Exponential separation**: Documents far from the query (in the
   learned hierarchy) are exponentially more distant than nearby ones.
   This gives sharper budget discrimination — relevant documents get
   disproportionately more budget — compared to Euclidean distance
   where separation grows only polynomially.

2. **Natural hierarchy encoding**: Multi-hop QA has implicit hierarchy
   (query → bridge entity → supporting docs → distractors). Poincaré
   embeddings represent such trees with $O(\log n)$ distortion (Sarkar,
   2011), while Euclidean embeddings require $O(n^{1/d})$.

3. **Concentration effect**: With inverse-distance allocation, the
   exponential separation means gold documents (2-3 out of 10-50)
   receive ~3× more budget than distractors on average. In Euclidean
   space, the same projector architecture yields only ~1.8× concentration.

## 4.4 Why LLMLingua-2 Fails on Multi-Hop QA

LLMLingua-2 optimizes a different objective: preserve tokens with high
perplexity under a small language model. This is appropriate for
single-document summarization where all content is relevant and the goal
is information density. For multi-document QA:

- **No relevance routing**: All documents receive equal attention.
  High-entropy tokens from irrelevant documents are preserved while
  low-entropy (but answer-containing) tokens from relevant documents
  may be discarded.

- **Token-level granularity is too fine**: The bottleneck in multi-hop
  QA is not "which tokens" but "which documents." Once the right
  documents are identified, even simple sentence selection (by cosine
  similarity) suffices.

Our two-stage design addresses both: Stage 1 (Poincaré routing) solves
the "which documents" problem; Stage 2 (cosine sentence selection)
solves the "which content" problem within each document.

## 4.5 Connection to Rate-Distortion Theory

In rate-distortion theory, the optimal encoder allocates more bits to
sources with higher distortion sensitivity. Analogously, HyperCompress
allocates more tokens to documents where information loss most impacts
downstream accuracy. The Poincaré distance acts as a learned
distortion-sensitivity estimator: documents closer to the query have
higher "answer distortion sensitivity" — removing their content is more
likely to cause incorrect answers.
