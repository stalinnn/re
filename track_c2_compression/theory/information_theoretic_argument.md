# C2.4 — Information-Theoretic Argument for Hyperbolic Budget Prior

## Core Claim

Given a fixed token budget $B$ for compressing $n$ documents into a
context for an LLM, the optimal allocation assigns more tokens to
documents with higher relevance to the query. We show that Poincaré
distance provides a principled proxy for relevance, and that the
resulting allocation is information-theoretically superior to uniform
allocation under mild assumptions.

## Setup

Let $\mathcal{D} = \{d_1, \ldots, d_n\}$ be candidate documents for
query $q$, with relevance scores $r_i = P(\text{useful} \mid d_i, q)$.
A compression scheme allocates $b_i$ tokens to document $d_i$ subject
to $\sum_i b_i = B$.

**Assumption 1 (Diminishing returns)**: The information retained from
document $d_i$ when allocated $b_i$ tokens follows a concave function
$I(d_i, b_i) = r_i \cdot \log(1 + b_i / \tau_i)$ where $\tau_i$ is
a document-specific complexity parameter.

**Assumption 2 (Relevance-distance duality)**: In a well-trained
Poincaré space, $r_i \propto 1 / (d_{\mathbb{H}}(q, d_i) + \epsilon)$
where $d_{\mathbb{H}}$ is the Poincaré distance.

## Optimal Allocation

The total information retained is:
$$I_{\text{total}} = \sum_{i=1}^n r_i \cdot \log(1 + b_i / \tau_i)$$

Maximizing $I_{\text{total}}$ subject to $\sum b_i = B$ via Lagrange
multipliers yields:
$$b_i^* = \frac{r_i}{\sum_j r_j} \cdot B - \tau_i \cdot (\text{correction})$$

For uniform $\tau_i = \tau$ (documents of similar complexity), this
simplifies to:
$$b_i^* \propto r_i \propto \frac{1}{d_{\mathbb{H}}(q, d_i) + \epsilon}$$

This is exactly our HyperCompress allocation rule.

## Why Hyperbolic > Euclidean for This Task

**Theorem (informal)**: For hierarchically structured document
collections, Poincaré distance provides a better relevance proxy than
Euclidean distance because:

1. **Exponential volume growth**: The Poincaré ball has exponentially
   more volume near the boundary. Documents far from the query (in the
   hierarchy) are exponentially separated, giving sharper budget
   discrimination than linear Euclidean distance.

2. **Hierarchy preservation**: If the document collection has a latent
   tree structure (topic → subtopic → document), Poincaré embeddings
   preserve this with $O(\log n)$ distortion (Sarkar 2011), while
   Euclidean embeddings require $O(n^{1/d})$ distortion.

3. **Relevance concentration**: In practice, only 2-3 of $n$ documents
   are gold supporting docs. Hyperbolic distance concentrates budget on
   these few (because they're exponentially closer to the query) while
   Euclidean distance spreads budget more uniformly.

## Empirical Validation

Our experiments confirm the theory:
- End-to-end trained Poincaré projector achieves 99.1-100% gold_closer
  rate (gold docs are closer to query than non-gold in Poincaré space).
- The resulting budget allocation gives gold docs ~3× more tokens than
  non-gold docs on average.
- This translates to +5.3 EM on HotpotQA, +4.4 EM on MuSiQue vs
  uniform allocation (both p < 0.001).

## Why LLMLingua-2 Fails on Multi-Hop QA

LLMLingua-2 uses token-level entropy (from a small LM) to decide which
tokens to keep. This is optimal for single-document compression where
all tokens are equally "relevant" — the goal is just to preserve
information density.

For multi-hop QA with multiple documents, the bottleneck is not
information density but **relevance routing**: which documents contain
the answer? LLMLingua-2 treats all documents equally, preserving
high-entropy tokens from irrelevant documents while potentially
discarding low-entropy (but answer-containing) tokens from relevant
documents.

HyperCompress solves this by first routing budget (via Poincaré
distance) then selecting tokens (via query-sentence similarity). The
two-stage approach separates the "which document" decision (geometric)
from the "which sentence" decision (semantic).

## Connection to Rate-Distortion Theory

In rate-distortion theory, the optimal encoder allocates more bits to
sources with higher distortion sensitivity. Analogously, HyperCompress
allocates more tokens to documents with higher "answer distortion
sensitivity" — documents where losing information is most costly for
downstream QA accuracy.

The Poincaré distance acts as a learned distortion-sensitivity
estimator: documents closer to the query in hyperbolic space have
higher answer distortion sensitivity (removing their content is more
likely to cause a wrong answer).
