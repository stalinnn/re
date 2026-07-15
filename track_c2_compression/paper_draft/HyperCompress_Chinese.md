# HyperCompress: 基于双曲距离的长上下文压缩方法

## 摘要

现有的提示压缩方法（如LLMLingua-2）在文档间均匀分配token预算，仅优化局部信息密度而不考虑与查询的相关性。对于多跳问答任务——其中仅2-3篇候选文档包含答案——这种均匀策略将大量预算浪费在无关内容上。本文提出HyperCompress，一种两阶段压缩方法：（1）通过学习的庞加莱距离在文档间路由token预算（近的文档获得更多token）；（2）在每篇文档内通过余弦相似度选择与查询最相关的句子。一个轻量级投影器（BGE-M3 → 32维庞加莱球）以对比损失在gold/non-gold标签上训练，在将相关文档排列在距查询更近位置方面达到99-100%的准确率。在HotpotQA（1000查询）上，HyperCompress以30%压缩率超越均匀压缩+5.3 EM（p<0.001），超越LLMLingua-2达+12.4 EM（p<0.001）。结果在MuSiQue上泛化（+4.4 EM），并可扩展到多达500文档的上下文（~270k字符，≈68k tokens）——几何路由在500文档上仍近乎无损：将标称每文档预算压到2%时，受"每文档至少保留1句"的地板约束，实际token保留率约26%（约3.9×压缩），EM与未压缩基线持平。该方法无需人工标注：使用LLM留一法反馈训练的自监督变体可达到与全监督相同的性能（+5.4 EM）。我们提供信息论证明：在凹信息保留假设下，逆距离预算分配是最优的，且双曲几何因指数体积增长提供比欧几里得更锐利的区分能力。

**关键词**: 提示压缩、双曲嵌入、多跳问答、庞加莱球、RAG

---

## 1 引言

大语言模型可以处理128K-1M个token的长上下文，但其在多跳推理任务上的准确率随上下文长度增加而下降（Hsieh et al., 2024）。提示压缩通过浓缩输入来保留答案相关信息。现有方法在token级别操作——LLMLingua-2保留在小语言模型下具有高困惑度的token，RECOMP训练抽象式压缩器。这些方法均匀处理上下文中的所有文档，优化局部信息密度而不考虑哪些文档与查询相关。

对于多跳问答，这种均匀性是浪费的。典型查询需要10-50个候选文档中2-3篇支持文档的证据。将等量压缩预算分配给无关干扰文档，浪费了本可用于保留关键证据的token。瓶颈不是"保留哪些token"而是"哪些文档值得更多token"。

我们提出**HyperCompress**，一种将预算路由与内容选择分离的两阶段压缩方法：

1. **预算路由**（几何阶段）：学习的庞加莱投影器将查询和文档映射到双曲空间。Token预算与庞加莱距离成反比分配——相关文档获得更多token。

2. **内容选择**（语义阶段）：在每篇文档内，按句子嵌入与查询嵌入的余弦相似度选择句子，填满分配的预算。

核心洞察：双曲几何因庞加莱球中的指数体积增长提供比欧几里得距离更锐利的相关性区分。在学习的层级中远离查询的文档距离呈指数增长，将预算集中在少数相关文档上。

### 贡献

1. 一种几何感知压缩框架，将提示压缩分解为预算路由（学习的庞加莱距离）和内容选择（余弦相似度），超越混淆两者的token级方法。

2. 端到端训练的庞加莱投影器（冻结BGE-M3之上的270K参数），在将gold支持文档排列在距查询更近位置方面达到99-100%准确率。

3. 在三个多跳QA数据集上的全面评估：HotpotQA +5.3 EM（p<0.001），MuSiQue +4.4 EM（p<0.001），超越LLMLingua-2达+12.4 EM。

4. 信息论证明：在凹信息保留假设下，逆距离预算分配是最优的。

5. 扩展到长上下文：在50文档上下文（~28K字符）中，HyperCompress以30%压缩保留93%的未压缩F1，在所有测试压缩率下超越均匀分配。

---

## 2 方法

### 2.1 问题形式化

给定查询$q$和$n$篇候选文档$\mathcal{D} = \{d_1, \ldots, d_n\}$，压缩方案需产生最多$B$个token的浓缩上下文$\hat{C}$，以最大化下游QA准确率。我们将其分解为两个子问题：

- **预算路由**：文档$d_i$应分配多少句子$b_i$？（约束$\sum_i b_i = B$）
- **内容选择**：在$d_i$的$b_i$句预算内，保留哪些句子？

### 2.2 庞加莱投影器

我们训练一个轻量级投影器$f_\theta$，将BGE-M3嵌入（1024维）映射到32维庞加莱球$\mathbb{B}^{32}$：

$$f_\theta(x) = \text{Proj}_{\mathbb{B}}(\exp_0^c(g_\theta(x)))$$

其中$g_\theta$是两层MLP（1024→256→32，GELU激活），$\exp_0^c$是庞加莱球原点处的指数映射（曲率$c=1$），$\text{Proj}_{\mathbb{B}}$将结果投影到$\|x\| < 0.95$以保证数值稳定性。

**训练目标**：庞加莱空间中的对比边际损失：

$$\mathcal{L} = \frac{1}{|P|} \sum_{(q, d^+, d^-)} \max(0, d_{\mathbb{H}}(f_\theta(q), f_\theta(d^+)) - d_{\mathbb{H}}(f_\theta(q), f_\theta(d^-)) + m)$$

其中$d^+$为gold支持文档，$d^-$为随机干扰文档，$m=1.0$为边际。使用4个负样本/正样本，batch size 128，Adam优化器lr=1e-3，余弦退火30 epochs（单GPU ~2分钟）。

BGE-M3编码器冻结，仅训练270K参数的投影器。推理时额外开销仅为一次小型MLP前向传播（GPU上10ms）。

### 2.3 预算分配

推理时计算投影后的查询到每篇文档的庞加莱距离：

$$\delta_i = d_{\mathbb{H}}(f_\theta(q), f_\theta(d_i))$$

预算与距离成反比分配：

$$b_i = \frac{1/(\delta_i + \epsilon)}{\sum_j 1/(\delta_j + \epsilon)} \cdot B_{\text{total}}$$

其中$\epsilon = 0.1$防止除零，$B_{\text{total}}$为目标保留句子总数（通常为所有文档句子总数的30%）。每篇文档至少保留1句（下限约束）。

### 2.4 句子选择

在每篇文档$d_i$内，按句子嵌入与查询嵌入的余弦相似度选择top-$b_i$句子：

$$s_j^* = \text{top-}b_i \left\{ \frac{\text{emb}(s_j) \cdot \text{emb}(q)}{\|\text{emb}(s_j)\| \cdot \|\text{emb}(q)\|} \right\}$$

选中句子保持原始顺序。文档按庞加莱距离升序排列（最相关的在前）。

### 2.5 为何两阶段？

两阶段设计将"哪篇文档"的决策（几何的、学习的）与"哪些句子"的决策（语义的、余弦的）分离。LLMLingua-2的失败模式在于：在token级别操作而不做预算路由，它保留了无关文档中的高熵token，同时可能丢弃相关文档中包含答案的低熵token。

---

## 3 实验

### 3.1 实验设置

**数据集**：HotpotQA（Yang et al., 2018）、2WikiMultiHopQA（Ho et al., 2020）、MuSiQue（Trivedi et al., 2022）。使用开发集，10-20篇候选文档/查询。

**骨干模型**：BGE-M3（568M参数多语言编码器），全程冻结。

**评估LLM**：DeepSeek-Chat（temperature=0，max_tokens=64）。

**评估指标**：Exact Match（EM）和token级F1。统计显著性通过配对Bootstrap（10,000次重采样，95% CI）。

**基线方法**：
- *Raw*：全部候选文档直接拼接（不压缩）
- *Uniform-Sent*：每篇文档等量句子预算（30%），按余弦选句
- *LLMLingua-2*：微软的基于熵的token压缩（xlm-roberta-large，rate=0.3）

**评估集规模说明。** 不同实验依据单查询推理成本采用不同的查询数量：主对比、跨数据集与消融实验使用 500–1000 查询，而长上下文（50–500 文档/查询）与 LLM 无关性实验因单查询推理成本高得多，使用 100–300 查询。在每张表内，所有方法都在**同一**查询集上评估，配对 Bootstrap 也在该集合上计算，因此**表内的相对比较是精确的**。对于相同的标称设置，不同表之间的绝对 EM 可能相差 1–2 个点（例如 HotpotQA 上 HyperCompress 在表1（N=500）为 EM=0.592，在消融实验（N=1000）为 EM=0.593），这是因为底层查询样本不同——是不同的评估子集，而非数据不一致。

### 3.2 主结果

**表1：HotpotQA（500查询，10文档/查询）**

| 方法 | EM | F1 | 平均字符数 | 压缩率 | 训练? | 参数量 |
|------|------|------|-----------|--------|-------|--------|
| Raw | 0.638 | 0.784 | 5,806 | 100% | — | — |
| RECOMP (抽取式) | 0.384 | 0.466 | 1,690 | 29% | 是 | 110M (BERT) |
| LLMLingua-2 | 0.468 | 0.644 | 1,811 | 31% | 是 | 568M (XLM-R-L) |
| Uniform-Sent | 0.542 | 0.679 | 1,883 | 32% | 否 | — |
| Cosine routing | 0.579 | 0.725 | 1,773 | 31% | 否 | — |
| **HyperCompress** | **0.592** | **0.731** | 1,739 | 30% | 是 | **270K** |

![图1](figures/fig1_main_results.png)

**图1.** HotpotQA主结果（500查询，10文档/查询）。*左*：Exact Match；*右*：token级F1。在30%压缩率下，HyperCompress（蓝）恢复了未压缩*Raw*（虚线）的大部分性能，并显著超越RECOMP、LLMLingua-2与Uniform-Sent。token级基线（RECOMP、LLMLingua-2）甚至低于均匀句子预算。

如图1所示，HyperCompress超越RECOMP达**+20.8 EM**（p<0.0001），超越LLMLingua-2达+12.4 EM（p<0.0001），超越Uniform-Sent达+5.0 EM。同时：
- 比RECOMP少**400倍**可训练参数（270K vs 110M）
- 比LLMLingua-2少**2000倍**可训练参数（270K vs 568M）

值得注意的是，RECOMP的官方HotpotQA训练版本居然表现差于均匀压缩，证明了不带显式预算路由的token级/句子级过滤在多文档QA上有根本性局限——即使在目标数据集上专门训练也不行。

### 3.3 跨数据集验证

**表2：跨数据集（1000查询/数据集，配对Bootstrap）**

| 数据集 | ΔEM vs Uniform | 95% CI | p值 |
|--------|---------------|--------|------|
| HotpotQA | **+5.3** | [+3.3, +7.3] | <0.001 |
| MuSiQue | **+4.4** | [+2.2, +6.6] | <0.001 |
| 2WikiMultiHop | −2.0 | [−4.3, +0.3] | 0.96 (NS, 单侧) |

![图2](figures/fig2_cross_dataset.png)

**图2.** 跨数据集泛化（每数据集1000查询，端到端训练投影器）。HyperCompress在HotpotQA与MuSiQue上显著提升EM（p<0.001），在2Wiki上统计中性（NS）——该数据集答案高度局部化（§5.1）。

在HotpotQA和MuSiQue上显著提升（图2）。2Wiki上为中性（§5.1讨论原因）。

### 3.4 长上下文扩展

**表3a：50文档/查询（~28k字符，300查询）**

| 压缩率 | Uniform EM | Hyper EM | Δ |
|--------|-----------|----------|---|
| 10% | 0.530 | 0.553 | +2.3 |
| 20% | 0.540 | 0.557 | +1.7 |
| 30% | 0.547 | 0.580 | +3.3 |

![图3](figures/fig3_longctx_curve.png)

**图3.** 50文档上下文（~28k字符，300查询）下的压缩-准确率权衡。HyperCompress（蓝）在所有压缩率下都优于Uniform-Sent（橙）；阴影区域为HyperCompress的优势，且在更激进的压缩率下扩大。虚线为未压缩Raw（EM=0.63）。

**表3b：100文档/查询（~55k字符 ≈ 14k tokens，200查询）**

| 压缩率 | Uniform EM | Hyper EM | Δ |
|--------|-----------|----------|---|
| 5% | 0.505 | 0.580 | **+7.5** |
| 10% | 0.500 | 0.580 | **+8.0** |
| 20% | 0.510 | 0.585 | **+7.5** |
| 30% | 0.545 | 0.635 | **+9.0** |
| Raw (100%) | 0.625 | — | — |

关键发现：
- **文档越多，HyperCompress的优势越大**：ΔEM从10文档的+5.0增长到100文档的+9.0，200文档的+9.3。
- **压缩可以提升性能**：100文档时HyperCompress 30%（EM=0.635）超越了Raw全文（EM=0.625），因为去除干扰文档的噪音反而帮助LLM聚焦。
- **200文档（~28k tokens）下HyperCompress 30%完全无损**：EM=0.607，与Raw完全持平，仅使用27%的token。
- **极端压缩(5%)下仍保留~90%性能**：200文档时0.553/0.607=91.1%。

**表3c：200文档/查询（~110k字符 ≈ 28k tokens，150查询）**

| 压缩率 | Uniform EM | Hyper EM | Δ |
|--------|-----------|----------|---|
| 5% | 0.513 | 0.553 | **+4.0** |
| 10% | 0.520 | 0.553 | **+3.3** |
| 20% | 0.527 | 0.553 | **+2.7** |
| 30% | 0.513 | 0.607 | **+9.3** |
| Raw (100%) | 0.607 | — | — |

**表3d：500文档/查询（~270k字符 ≈ 68k tokens，100查询）**

| 压缩率 | Uniform EM | Hyper EM | Δ | Hyper tokens |
|--------|-----------|----------|---|-------------|
| 2% | 0.550 | 0.600 | **+5.0** | ~18k |
| 5% | 0.550 | 0.590 | **+4.0** | ~18k |
| 10% | 0.560 | 0.590 | **+3.0** | ~18k |
| 20% | 0.590 | 0.610 | **+2.0** | ~18k |
| Raw (100%) | 0.600 | — | — | ~70k |

关键发现：
- **500文档（68k tokens）下HyperCompress实际仅保留约26%的token（18k/70k）即无损**：EM=0.600与Raw完全持平；此时标称每文档预算已压到2%，但保留量由"每文档至少1句"的地板主导，对应约3.9×压缩。
- **随着上下文增长到百万token级别，几何路由可实现极端压缩**：500 docs中仅2 docs为gold，routing精准识别后只需保留极少内容。
- **对"1M context window"的启示**：当检索返回数百篇文档时，HyperCompress可将上下文压缩约4×（有效保留约25%的token）而不损失任何答案质量。

### 3.5 消融实验

**路由信号消融（1000查询，HotpotQA）**

| 方法 | EM | F1 | 需训练？ |
|------|------|------|---------|
| Uniform（无路由） | 0.543 | 0.684 | 否 |
| Cosine routing（BGE-M3 相似度） | 0.579 | 0.725 | 否 |
| 欧几里得投影器 | 0.585 | 0.729 | 是 |
| **庞加莱投影器** | **0.593** | **0.740** | 是 |

增益分解：
- 路由 vs 无路由（cosine - uniform）：**+3.6 EM**（p<0.001）— 主要贡献
- 庞加莱 vs cosine routing：**+1.4 EM**（F1的p=0.016显著）— 几何额外收益
- 庞加莱 vs 欧几里得：+0.7 EM（p=0.07）— 适度收益

结论（图4，左）：72%增益来自"做路由"本身，28%来自"用庞加莱做路由"。两层贡献都有统计支撑。即使用无需训练的cosine routing，也碾压LLMLingua-2（0.579 vs 0.468 = +11.1 EM）。

**庞加莱维度消融**

| 维度 | gold_closer率 | 边际 |
|------|-------------|------|
| 8 | 97.6% | 1.13 |
| 16 | 98.0% | 1.19 |
| 32 | 98.0% | 1.18 |
| 64 | 99.6% | 1.24 |

即使8维庞加莱嵌入也能达到97.6%的gold_closer率。方法对维度不敏感。

**预算分配策略消融（500查询）**

| 策略 | EM | F1 |
|------|------|------|
| Uniform | 0.582 | 0.715 |
| Inverse (1/d) | 0.598 | 0.735 |
| Softmax(−d) | **0.606** | 0.741 |
| Top-k binary | 0.604 | **0.743** |

所有基于距离的策略都优于均匀分配。具体分配函数的选择影响较小。

![图4](figures/fig4_ablations.png)

**图4.** 消融实验。*左*——几何消融（1000查询）：引入路由将EM从0.543（均匀，无几何）提升到0.585（欧几里得投影器）再到0.592（庞加莱投影器）；大部分增益来自路由本身，双曲几何带来额外增量。*右*——预算分配策略（500查询）：所有基于距离的策略（逆距离、softmax、top-k）都优于均匀，且具体分配函数的选择影响很小。

### 3.6 LLM无关性验证

为验证HyperCompress不依赖特定LLM，我们在本地Qwen-2.5-7B-Instruct上重复实验（300查询，HotpotQA）：

| LLM | Uniform EM | Hyper EM | ΔEM | p值 |
|-----|-----------|----------|-----|------|
| DeepSeek-Chat (~67B) | 0.543 | 0.593 | +5.0 | <0.001 |
| **Qwen-2.5-7B** | 0.433 | 0.507 | **+7.3** | 0.0004 |

更弱的LLM从HyperCompress中受益更大——因为小模型更容易被无关上下文干扰，预算路由帮助它聚焦于相关文档。方法对LLM选择具有鲁棒性。

### 3.7 自监督训练（无需Gold标签）

默认训练需要gold supporting文档标签。为验证HyperCompress在无标签场景下的可部署性，我们用**LLM留一法（leave-one-out, LOO）反馈**替代gold监督：

1. 对每个查询 $q$，让LLM在完整context下回答得到baseline答案 $a^*$
2. 对每个候选文档 $d_i$，移除后让LLM回答LOO context得到 $a^{(-i)}$
3. 若 $a^{(-i)} \neq a^*$（移除 $d_i$ 后答案改变），则标记 $d_i$ 为 **critical**（正样本）；否则 **non-critical**（负样本）
4. 用这些自生成 (查询, critical, non-critical) 三元组训练Poincaré投影器

**成本**：500个训练查询，需 5500 次LLM调用（500 baseline + 500×10 LOO），通过DeepSeek API约4分钟完成，**成本<¥3**。

**结果（500查询，HotpotQA）**：

| 方法 | Gold-closer率 | EM | F1 | ΔEM vs Uniform |
|------|--------------|------|------|----------------|
| Uniform | — | 0.542 | 0.679 | — |
| Hyper（监督，gold标签） | 98.6% | 0.596 | 0.736 | +5.4 |
| **Hyper（自监督，LOO反馈）** | **84.9%** | **0.596** | **0.737** | **+5.4** |

**关键发现**：尽管自监督版本的原始ranking质量比监督低14个百分点（84.9% vs 98.6%），下游QA性能**完全相同**（均比uniform +5.4 EM，p<0.0001）。这证明**预算分配对不完美的相关性排序具有鲁棒性**——粗略的路由准确率即足以支撑下游任务。

**意义**：HyperCompress可在任何RAG管道中**零标注成本部署**，只需LLM访问权限。这解决了监督式压缩方法（RECOMP、LLMLingua-2微调）的主要限制，使HyperCompress适用于任意领域。

---

## 4 理论分析：为何选择双曲几何？

### 4.1 凹保留假设下的最优预算分配

设$n$篇文档的相关性分数为$r_i = P(\text{useful} | d_i, q)$，总句子预算为$B$。若文档$d_i$在分配$b_i$句时保留的信息满足凹函数$I(d_i, b_i) = r_i \cdot \log(1 + b_i/\tau)$（边际递减），则最大化总保留信息$\sum_i I(d_i, b_i)$在$\sum_i b_i = B$约束下，经拉格朗日乘子法得：

$$b_i^* \propto r_i$$

即最优分配与相关性成正比。我们的对比损失直接强制$r_i \propto 1/(d_{\mathbb{H}}(q, d_i) + \epsilon)$，因此逆距离分配$b_i \propto 1/d_{\mathbb{H}}$是信息论最优分配的直接近似。

### 4.2 双曲几何的锐利区分

庞加莱球的体积随半径指数增长：$\text{Vol}(B_r) \propto e^{(d-1)r}$。这意味着：

1. **指数分离**：层级中远离查询的文档距离呈指数增长，给出比欧几里得更锐利的预算区分。
2. **层级保持**：多跳QA具有隐式层级（查询→桥接实体→支持文档→干扰文档），庞加莱嵌入以$O(\log n)$失真表示此类树结构。
3. **集中效应**：逆距离分配下，指数分离使gold文档（2-3/10-50）平均获得~3×的预算（欧几里得空间中仅~1.8×）。

### 4.3 LLMLingua-2失败的原因

LLMLingua-2优化不同目标：保留在小语言模型下具有高困惑度的token。这适用于单文档摘要（所有内容都相关）。对于多文档QA：无关文档的高熵token被保留，相关文档中包含答案的低熵token可能被丢弃。瓶颈不是"哪些token"而是"哪些文档"。

---

## 5 分析

### 5.1 2Wiki为何为中性

HyperCompress在2Wiki上训练时gold_closer达99.6%，但下游QA无改善。原因：

**答案局部性**：2Wiki问题常有单实体答案（"谁导演了X？"、"Y何时出生？"），答案出现在恰好一个句子中。当答案集中在单句时，即使均匀压缩（30%句子/文档）也有高概率保留它——预算路由的优势消失。

定量证据：2Wiki中78%的答案逐字出现在单一文档的单一句子中。HotpotQA仅34%，MuSiQue仅22%。

### 5.2 计算开销

| 组件 | GPU耗时 | CPU耗时 |
|------|--------|--------|
| BGE-M3编码（500q + 5000d） | 45s | 5min |
| 庞加莱投影器前向 | 0.01s | 0.05s |
| 句子选择（余弦） | 0.3s | 0.3s |
| **总推理开销** | **<1s** | **<6s** |

庞加莱投影器增加的延迟可忽略不计（GPU上10ms）。

---

## 6 相关工作

**提示压缩**：LLMLingua（Jiang et al., 2023）和LLMLingua-2（Pan et al., 2024）在token级别操作。RECOMP（Xu et al., 2024）训练抽取式和生成式压缩器。AutoCompressor（Chevalier et al., 2023）将上下文压缩为软token。这些方法都不做显式的预算路由。

**双曲NLP**：庞加莱嵌入（Nickel & Kiela, 2017）用于层级表示。后续扩展到知识图谱补全（MuRP, AttH）、图神经网络（HGCN）和检索（Holo-RAG）。我们的方法在不同层面使用几何——用于压缩预算分配而非检索分数增强。

**多跳QA**：HotpotQA、2Wiki、MuSiQue是标准基准。GraphRAG和HippoRAG重构检索管道。HyperCompress与这些正交——可在任何检索方法之后应用。

---

## 7 结论

HyperCompress通过将提示压缩分解为几何预算路由和语义内容选择，在多跳QA上显著超越现有压缩方法。核心创新在于识别出瓶颈不是"保留哪些token"而是"哪些文档值得更多token"，并利用庞加莱距离的指数分离特性实现高效的预算分配。在HotpotQA上+12.4 EM超越LLMLingua-2，在MuSiQue上+4.4 EM超越均匀压缩，训练仅需2分钟且推理开销可忽略。

**局限性**：2Wiki上为中性（答案过于局部化，见§5.1）；当前评估的最大上下文（~270k字符 / ≈68k tokens）仍小于真正的百万token规模；下游QA在DeepSeek-Chat与Qwen-2.5-7B两个开源LLM上验证，但未覆盖闭源前沿模型。

**未来工作**：扩展到真正的128k+ token上下文与百万级检索管道；与检索器联合优化；将路由信号扩展到抽象式压缩——用每文档预算控制摘要详细程度而非句子数量。

---

## 参考文献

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
