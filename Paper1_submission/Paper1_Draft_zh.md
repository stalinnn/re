# 主体与尾部：LLM 的前向-only 结构化 FFN 剪枝，以及 SwiGLU 的校准位置修正

## 摘要

对前馈网络（FFN）做结构化剪枝会移除整个神经元，因此能带来真实的推理收益；但在中高稀疏度下，重要性准则会显著影响结果。本文针对现代 SwiGLU LLM 的 *forward-only*（零阶）FFN 剪枝提出三点贡献。

**(1) 带内置空对照的校准位置修正。** 对 SwiGLU FFN 收集前向重要性统计时，必须在 *post-gate* 位置收集（即 `down_proj` 的输入，`h = silu(W_gate·x) ⊙ W_up·x`），而不是朴素 Wanda 风格迁移中使用的 *pre-gate* 位置（`a_up = W_up·x`）。在 pre-gate 位置收集统计会让我们聚合统计中的三种主要前向方法（Wanda、FLAP 和 Dual-Abs）在 LLaMA-3.1-8B / LLaMA-3.2-1B / Qwen2.5-7B 上平均损失 **+14.3 / +8.9 / +6.6** 个准确率点（每个 3 seeds，sp = 0.50）。第四种前向统计 Dual-Signed 单独报告，噪声更大，并包含一个 1B 例外。基于梯度的 Taylor-FO 不消费前向统计，在同样切换下只承受 **Δ ∈ {−0.02, −0.15, −0.11}** —— 这构成一个内置空对照，证明该现象是前向统计特异性的，而不是一般性的重新校准伪影。与之配套的 mask-scope 轴在 checkpoint 和 mask 匹配时是代数上的 bit-identical 空操作（`silu(g)·0 = 0`）。

**(2) 一个简单的双轴前向准则，可以匹配或超过五个 baseline。** 在修正后的流水线下，**Thermo-Dual** —— 一个主体轨道（`|W|·E[|X|]`）和尾部轨道（`|W|·max|X|`）的并集 —— 在五种架构（LLaMA-3.2-1B、LLaMA-3.1-8B、Qwen2.5-7B、Mistral-7B-v0.3 和 Qwen2.5-32B）上匹配或超过 weight-magnitude、Wanda、FLAP、SparseGPT-Importance 和 Taylor-FO；在 sp = 0.50 时，在 7B--8B 模型上相对 Wanda 有稳定的稠密模型配对准确率增益，范围为 **+2.5 到 +4.4** 个点；在 1B 上增益更小但仍为正。两个变体（`Dual-Abs` = `E[|X|]`，`Dual-Signed` = `|E[X]|`）在每个架构上都处于噪声范围内；Dual-Abs 在 Thermo-Dual 家族内部有更低的校准 σ，因此是我们命名的默认方案，而 Dual-Signed 在更大模型上均值更高。我们**不**主张存在按模型家族选择变体的规则。

**(3) 真实部署收益。** 将剪枝模型物理落盘后，LLaMA-3.1-8B 在 sp = 0.50 下获得 **1.37× / 1.25× / 1.45×** 的 prefill / decode / peak-memory 收益；在 Qwen2.5-32B 上，使用 128 对齐 keep-count 且 sp_eff ≈ 0.70 时扩大到 **2.02× / 1.83× / 2.26×** —— 使 32B 从只能放在单张 A800-80G 上（65 GB）变成可由单张 48 GB 卡服务（28.7 GB）。

每层约 4000 个存活 FFN 神经元形成一个容量等价交叉点，标记 Thermo-Dual 的 forward-only 优势开始变得不稳定且任务相关的位置。代码、统计缓存和完整 seed 级数据均已发布。

---

## 1. 引言

现代 LLM 的部署成本主要由每个 transformer block 的 FFN 决定。神经元级结构化 FFN 剪枝很有吸引力，因为它在保持矩阵乘法仍为稠密计算的同时，减少计算和内存。重要性准则覆盖了从 weight-magnitude、forward-norm（Wanda），到 fluctuation-based（FLAP），再到 gradient/Hessian（Taylor-FO、SparseGPT、LLM-Pruner）的方法。一个常见观点是：forward-only 方法更便宜但更弱，而且在 sp ≥ 0.5 时需要梯度信息才能保持准确率。

我们重新审视 SwiGLU FFN，发现这一图景在一定程度上来自校准统计收集位置的伪影。本文贡献如下：

**(1) 校准位置修正（主线）。** 在 gated FFN 中，真正重要的是 post-gate 激活，而不是 pre-gate 激活。非结构化 Wanda 的朴素迁移会 hook 在 `up_proj` 的输出上；而依赖感知工具（LLM-Pruner、FLAP）已经 hook 在 `down_proj` 的输入上。我们在三个 SwiGLU 架构上用梯度方法空对照量化了这个差距（§5.1）。我们明确指出，标准工具已经正确处理了这一点 —— 本文贡献是对该效应有多大、为什么会出现给出一个**干净的受控测量**，而不是声称整个领域都校准错了。

**(2) Thermo-Dual。** 它是主体轨道和尾部轨道的并集，把 Wanda 的单一 RMS 分数拆成两个大体不重叠的轴。它在五种架构上匹配或超过五个 baseline（§5.2），并给出诚实的多 seed 增益。

**(3) 区间 + 部署。** 每层约 4000 个存活神经元对应一个容量等价交叉点（§5.4），并且硬件实测的 wall-clock / memory 收益最高可在 32B 上形成部署等级变化（§5.8）。

我们有意将本文范围限制在稠密 FFN。稀疏 MoE 扩展（signed-mean 轨道的 router-frequency-invariance）属于姊妹论文。

---

## 2. 相关工作

**Gradient/Hessian 剪枝。** SparseGPT 和 LLM-Pruner 使用二阶/一阶信息；它们在低稀疏度下准确，但需要反向传播。我们使用 Taylor-FO（`|W|·|∂L/∂W|`）作为代表性梯度 baseline，同时也作为空对照。

**前向 / norm-based 剪枝。** Wanda 使用 `|W|·‖X‖`；FLAP 使用 `|W|·std(X)`（去均值）并带有 bias-compensation 步骤。为比较纯 ranking 准则，本文报告 FLAP/SparseGPT 的 importance-criterion-only 变体；带 bias compensation 的 FLAP 和端到端 LLM-Pruner 属于完整方法比较，不纳入本文主表范围。

**结构压缩。** SliceGPT、SLEB 使用投影 / 层丢弃；它们与神经元级剪枝互补。

**离群值 / massive activations。** 少数离群维度承载了不成比例的信息；我们的 spike 轨道直接捕捉这些维度。

---

## 3. 方法：Thermo-Dual

### 3.1 两个互补的前向统计

神经元 `i` 对应 `up_proj` / `gate_proj` 的一行，以及 `down_proj` 的一列。给定在 **`down_proj` 输入处**收集的校准激活 `X ∈ R^{N×d}`（即 §5.1 中的 post-SwiGLU 位置），我们为每个神经元定义：

- **主体轨道** `M_mean(i) = ‖W_down,:,i‖₂ · μᵢ`，其中 `μᵢ = E[|Xᵢ|]`
- **尾部轨道** `M_spike(i) = ‖W_down,:,i‖₂ · sᵢ`，其中 `sᵢ = max_t |X_{t,i}|`

### 3.2 并集 mask

对 keep-count `k = ⌊d(1−r)⌋`，分别保留两个轨道的 top `k/2`，再取并集；如果并集数量不足，则按最佳平均排名补齐：
`Keep = TopK(M_mean, k/2) ∪ TopK(M_spike, k/2)`。α-sweep 消融（Appendix）支持使用并集而不是加权和。默认的 `μ = E[|X|]` 是 **Dual-Abs**；变体 `μ = |E[X]|` 是 **Dual-Signed**。

### 3.3 为什么需要两个轴（主体–尾部分解）

Wanda 的 `E[X²] = E[|X|]² + Var(|X|)` 把“持续中等”的神经元和“偶尔很大”的神经元混在一起。主体轨道和尾部轨道将二者分离：在 8B 上，从 sp = 0.20 到 0.80，它们的 Top-K Jaccard 从 **0.71 → 0.25**（Appendix C），因此在紧预算下它们会选择几乎不重叠的人群，而并集能比任一单轴恢复更多信号（§5.5）。正交性是*必要但不充分*条件：第三个正交轴（active-fraction）尽管正交，却会让结果**下降 −5.58**（§5.5）。

### 3.4 成本

只需要前向传播；内存平坦；在 70B+ 模型梯度放不下的场景中仍可实现。

---

## 4. 实验设置

**模型。** LLaMA-3.2-1B（FFN 8192）、LLaMA-3.1-8B（14336）、Qwen2.5-7B-Instruct（18944）、Mistral-7B-v0.3（14336）、Qwen2.5-32B-Instruct（27648）。另包含一个 70B-AWQ-INT4 单元，作为部署精度尺度点。

**校准。** 128 × 512-token WikiText-2 序列；前向统计和 Taylor 梯度使用同一校准集。

**任务。** 通过 lm-eval-harness 做 zero-shot BoolQ / HellaSwag（acc_norm）/ PIQA（acc_norm）；headline = 3-task mean。WikiText-2 和 C4 上的 PPL 见 §5.6。

**Baselines。** Magnitude；Wanda；FLAP（WIFV/WIFN ranking，无 bias comp）；Taylor-FO；SparseGPT-Importance（无 reconstruction）；Thermo-Dual-{Abs,Signed}。

**Seeds。** 稠密主表 = 3 个独立 seeds（42、123、7）；32B 和 70B 是单 seed scale-up cells（受计算限制），并明确标注。

**稀疏度。** {20, 40, 50, 60, 70}% 结构化 FFN 稀疏度。

---

## 5. 结果

### 5.1 校准位置修正（主线）

SwiGLU 剪枝流水线需要确定两件事：(i) **stats site** —— pre-gate `a_up` 还是 post-gate `h`；(ii) **mask scope** —— 只 mask `up_proj` 行，还是同时 mask 三个投影。

**Mask scope 在产物匹配时是代数空操作。** 只把 `W_up[i,:]` 置零，会得到 `h[i] = silu(W_gate·x)[i]·0 = 0`，且在 IEEE bf16 下精确成立。因此，在 checkpoint、mask 和评估路径一致时，无论是否保留悬空的 `W_gate`/`W_down` 槽位，`down_proj` 输出都不变。经验上，15 个 cell 中有 13 个满足 `|Δ_mask| ≤ 0.85`；2 个离群点可追溯到过期的 8B checkpoint snapshot，而不是代数原因。“悬空计算”的直觉无法经受 gate 乘法检验。

**Stats site 才是真正的修正。** Pre-gate 统计按一个神经元在 gate 是 identity 时“本会产生”的幅度来排序；但 gate 可能把它压制到 ≈0。在 sp = 0.50、3 个 seeds 下，从 pre-gate 移到 post-gate（mask 固定为 up-only）得到：

| Method | 1B Δ_stats | 8B Δ_stats | Qwen-7B Δ_stats |
| :-- | ---: | ---: | ---: |
| Wanda | +8.05 ± 0.83 | +11.99 ± 1.83 | +3.59 ± 1.27 |
| FLAP | +12.75 ± 0.44 | +16.88 ± 0.39 | +9.26 ± 0.68 |
| Dual-Abs | +5.95 ± 0.75 | +13.98 ± 0.25 | +6.91 ± 0.98 |
| Dual-Signed | −0.74 ± 1.69 | +7.42 ± 4.75 | +2.54 ± 1.15 |
| **Taylor-FO (null)** | **−0.15 ± 0.01** | **−0.02 ± 0.10** | **−0.11 ± 0.15** |
| forward-mean (W+DA+FLAP) | **+8.92** | **+14.28** | **+6.59** |

前向方法与梯度方法的分裂是定性的：聚合统计中的三种主要前向方法都承受了很大的正向成本；Dual-Signed 噪声更大，但在 8B 和 Qwen-7B 上方向相同；梯度方法几乎没有成本（σ ≤ 0.15）。forward-mean 的幅度**不**跟随 FFN 宽度变化（Qwen-7B 最宽但最小），因此驱动因素是 pre-LN 激活分布，而不是容量。**我们对每个主表数值都采用 post-gate + SwiGLU-clean。**

![校准位置修正：pre-gate 与 post-gate 统计位置对比](pipeline_confounder_main.png)

### 5.2 主跨架构比较（诚实，多 seed）

3 seeds（42/123/7）均值 ± σ，sp = 0.50，3-task commonsense：

| Model | Wanda | FLAP | Taylor-FO | Dual-Signed | Dual-Abs |
| :-- | ---: | ---: | ---: | ---: | ---: |
| LLaMA-3.2-1B | 50.94 ± 0.51 | 51.26 ± 0.39 | 49.52 ± 0.52 | 50.25 ± 1.13 | **51.46 ± 0.23** |
| LLaMA-3.1-8B | 54.15 ± 0.23 | 56.12 ± 0.53 | 52.28 ± 0.75 | **57.68 ± 2.22** | 56.97 ± 0.44 |
| Qwen2.5-7B-Inst | 56.82 ± 0.43 | 55.85 ± 0.70 | 55.50 ± 3.60 | **61.20 ± 1.43** | 60.08 ± 0.85 |
| Mistral-7B-v0.3 | 55.00 ± 0.32 | 54.73 ± 0.12 | 53.82 ± 0.81 | **59.43 ± 0.21** | 57.50 ± 0.13 |

单 seed scale-up cells（已标注；不用于 headline gaps）：

| Model | Wanda | FLAP | Taylor-FO | Dual-Signed | Dual-Abs |
| :-- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5-32B-Inst (seed42) | 69.87 | 69.26 | n/a (OOM) | **77.23** | 73.50 |
| LLaMA-3.1-70B-INT4 (seed0) | 78.00 | 78.17 | n/a (Q-Lin) | 77.43 | **78.51** |

3 个干净 seeds 上的配对 gap：

| Model | Dual-Abs − Wanda | Dual-Abs − Taylor-FO | Dual-Signed − Wanda |
| :-- | ---: | ---: | ---: |
| 1B | +0.51 ± 0.68 | +1.94 ± 0.30 | −0.70 ± 1.21 |
| 8B | +2.82 ± 0.51 | +4.68 ± 0.72 | +3.54 ± 2.36 |
| Qwen-7B | +3.26 ± 0.99 | +4.58 ± 4.44 | +4.38 ± 1.01 |
| Mistral | +2.50 ± 0.21 | +3.68 ± 0.75 | +4.43 ± 0.18 |

**发现。**
- **Thermo-Dual 家族在全部五种架构上获胜。** 每一行中，Dual-Abs 或 Dual-Signed 都是最高方法（两个 scale-up cell 也是如此）。
- **两个变体在每个架构上都处于噪声范围内**（Dual-Abs − Dual-Signed = +1.21 / −0.72 / −1.12 / −1.93，对应 1B/8B/Qwen-7B/Mistral，σ ≈ 1–2）。Dual-Signed 在三个更大的模型上均值更高；Dual-Abs 赢得 1B，并且在**每个架构上都拥有 Thermo-Dual 家族内部更低的 σ**。因此，我们因其稳定性将 **Dual-Abs 命名为默认方案**，并把 Dual-Signed 作为更高均值变体报告。**我们不提出任何按模型家族选择的主张。**
- **sp = 0.50 时不需要梯度。** Thermo-Dual 在四个稠密架构上全部超过 Taylor-FO，配对增益为 +1.9 到 +4.7 个点。
- SparseGPT-Importance 作为 importance-only baseline 出现在稀疏度 sweep 和 appendix 级比较中；FLAP 是稠密主表里最强的单轴前向 baseline，但仍被 Thermo-Dual 家族压制。

### 5.3 稀疏度 sweep（LLaMA-3.1-8B）

| Sparsity | Wanda | FLAP | Taylor-FO | SparseGPT-Imp | Dual-Signed | Dual-Abs |
| :-: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20% | 72.81 | 68.49 | 73.08 | 68.66 | 75.65 | **75.85** |
| 40% | 56.84 | 60.41 | 60.04 | 57.16 | **65.73** | 63.61 |
| 50% | 48.14† | 55.43 | 48.70 | 51.53 | 57.55 | **58.64** |
| 60% | 46.32 | 50.68 | 46.31 | 43.14 | **53.24** | 50.99 |
| 70% | 43.01 | 43.03 | **44.86** | 40.33 | 43.18 | 43.17 |

† seed=0（见 §5.7）；该 sweep 是单 seed，应带着 ±2 点的 8B 噪声带阅读。Thermo-Dual 领先到 60%；70% 时 Taylor-FO 在 knowledge-heavy BoolQ 上重新领先 —— 这是区间交叉（§5.4）。

### 5.4 容量等价交叉点（≈4000 个存活神经元）

交叉点由*绝对存活容量*控制，而不是由相对稀疏度控制：8B@70% = 4301 个存活神经元，Qwen-7B@80% = 3789，二者都接近边界；Qwen-7B@70% = 5683，仍在边界之上（没有发生交叉）。一个**容量匹配**测试 —— 1B@sp=0.65 与 8B@sp=0.80，二者存活数均为 2867 —— 在 8× 参数范围内给出**完全相同的一次性 ranking**（FLAP 第一，Taylor-FO 最后一），确认该阈值具有模型不变性。高于 ≈4000 个神经元时，forward-only Thermo-Dual 在 accuracy ranking 上稳定且足够；低于该值时，Thermo-Dual 优势不再有保证：部分 accuracy cell 偏向梯度信息，而容量匹配测试和 PPL cell 则偏向 FLAP 或 Wanda 等前向准则。*（LoRA recovery 作为第二个尺度相关轴，以及 OWL 层分配，见 Appendix；它们不改变 headline。）*

### 5.5 主体–尾部机制与 active-fraction 负结果

8B/50% 的单轨分解：Mean-abs 单独为 48.98，Spike 单独为 43.51，它们的并集达到 **58.64**（相比两个组件分别 +9.66 / +15.13）。第三个正交轴（active-fraction `P(|X| > 3E|X|)`，与两条轨道的 Top-K Jaccard < 0.30）尽管正交，却会**损失 −5.58** —— 正交性是必要但不充分的功能重要性条件。

### 5.6 困惑度（WikiText-2 / C4）

在中等稀疏度下，forward-only Thermo-Dual 在 7–8B 模型的 C4 上最好或接近最好；Taylor-FO 在每个模型、每个稀疏度下都是**最差 PPL**（它在 70% 的 accuracy 胜利是 BoolQ-specific，而不是语言建模恢复）。Wanda 是 70% 下最可靠的 PPL 选择。在比较 Wanda 与 Thermo-Dual 时，PPL 不是下游准确率的可靠代理。完整表格见 Appendix。

### 5.7 校准鲁棒性，以及为什么主表不报告 seed=0

在 8B/sp=0.50 的 3 个 seeds 上，σ 排序是 Wanda 0.23 < Dual-Abs 0.44 < FLAP 0.53 < Taylor-FO 0.75 ≪ Dual-Signed 2.22。**seed=0 是异常点**：在 8B 上，它让 Wanda 成为 −6.0 点离群（48.14 vs 3-seed 54.15），同时让 Dual-Abs 高出 +1.7；如果纳入 seed=0，会把 Dual-Abs 相对 Wanda 的 gap 放大到 +10.5，而 3-seed gap 是 **+2.82 ± 0.51**。在 Qwen-7B 上，seed=0 会把 Dual-Abs 抬高 +2.8。因此，我们在 §5.2 只报告 3 个独立 seeds（42/123/7），并对单 seed cells（32B、70B）明确标注约 ±2 点不确定性。Dual-Signed 在 8B 上的高 σ **没有**在 Mistral 上复现（σ = 0.21），所以这是 8B-specific artifact，而不是普遍脆弱性 —— 但这正是我们把 Thermo-Dual 家族内部低 σ 的 Dual-Abs 命名为默认方案的原因。

### 5.8 真实硬件上的 wall-clock 和内存（A800-80G，bf16）

将 keep-mask 物理压缩成更小的 `nn.Linear`（bit-identity 已验证，Appendix F）：

| Model | Config | Prefill 2K | Decode | Peak mem |
| :-- | :-- | ---: | ---: | ---: |
| LLaMA-3.1-8B | sp=0.50 | 1.37× | 1.25× | 1.45× |
| LLaMA-3.1-8B | sp_eff≈0.70 + pad-128 | **1.66×** | 1.25× | 1.76× |
| Qwen2.5-7B | sp=0.50 | 1.45× | 1.25× | 1.47× |
| Qwen2.5-7B | sp_eff≈0.70 + pad-128 | **1.77×** | 1.28× | 1.81× |
| Qwen2.5-32B | sp=0.50 | 1.56× | 1.47× | 1.66× |
| Qwen2.5-32B | sp_eff≈0.70 + pad-128 | **2.02×** | **1.83×** | **2.26×** |

Decode speedup 随 FFN-fraction 增大而增大（1B 约 1.0×，7–8B 为 1.25×，32B 为 1.47×）。将每层 keep-count 向上舍入到 128 的倍数（稀疏度成本 ≤0.4%）消除了 cuBLAS tile-alignment artifact，并使 sp ≈ 0.70 在本文报告的每个 7B+ 部署指标上都严格 Pareto 优于 sp = 0.50。对 32B 而言，压缩将 peak memory 从 **65 GB → 28.7 GB**，形成部署等级变化（只能单 A800 → 单张 48 GB 卡）。

---

## 6. 讨论与局限

- **操作点。** 50% 结构化 FFN 剪枝是有损的（8B commonsense 81→57；LLaMA 上 MMLU 接近 chance floor）。本文贡献是*相对*方法排序 + 流水线修正 + 部署，并且在 20–40% 稀疏度和使用 LoRA recovery 时最强（Appendix）。
- **简化 baseline。** FLAP（无 bias comp）和 SparseGPT（无 reconstruction）都是 importance-criterion-only；完整方法比较不纳入本文主表范围。
- **单 seed scale-up。** 32B 和 70B-INT4 是单 seed；bf16 70B 和多 seed 32B 是未来工作。
- **无家族规则。** 我们明确不推荐按模型家族选择变体；家族内 gap 处于校准噪声范围内。默认使用 Dual-Abs（在 Thermo-Dual 家族内部 σ 更低）；如果 held-out 检查偏向 Dual-Signed，则可以尝试 Dual-Signed。
- **MoE。** 稀疏 MoE 扩展（Mixtral、signed-mean track 的 router-invariance）属于姊妹论文；本文不主张该部分。
- **无阈值理论。** ≈4000 神经元交叉点是在两个模型家族上经验得到的；我们还没有预测该数字的理论。

---

## 7. 结论

SwiGLU LLM 的 forward-only FFN 剪枝曾被低估，部分原因是一个校准位置陷阱：在 post-gate 位置收集统计后，一个简单的主体+尾部并集（Thermo-Dual）在 sp = 0.50 下跨五种架构匹配或超过五个 baseline —— 包括梯度和 Hessian 风格的重要性 baseline —— 并且在 7B--8B 模型上相对 Wanda 有诚实的稠密模型 +2.5 到 +4.4 配对点增益，在 1B 上也有更小的正增益。低于约 4000 个存活神经元后，这个 forward-only 优势会变得不稳定且任务相关。两个变体处于噪声范围内；Dual-Abs 是家族内部的稳定默认方案。物理压缩后，在 32B 上最高可得到 2.0× prefill / 2.3× memory 的部署等级变化。我们发布代码、缓存和完整 seed 级数据。

---

## 附录：补充实验与复现材料

- **A.** α-sweep（union vs weighted-sum vs max）；calibration-size；Dual-Abs vs Dual-Signed 完整表。
- **B.** Stats-site analysis：per-seed 数字（B.1）、bf16 mask-scope null proof（B.2）、forward-vs-gradient structural argument（B.3）、1B/Qwen-7B replication（B.5/B.6）。来源：`../diagnostics/p06_cross_arch_v14c.md`。
- **C.** Bulk–tail Jaccard 表（`../diagnostics/results/overlap_per_layer.npz`）。
- **D.** 完整 PPL 表（`../diagnostics/ppl_sweep_*.log`）。
- **E.** LoRA recovery（scale-dependent second axis）+ OWL allocation。
- **F.** Mask → physical-compression bit-identity check（`../diagnostics/compress_pruned.py`）。

**数据来源。** 每个稠密主表 cell 都由 `recompute_main_table.py` 从 `../diagnostics/results/multiseed_{1b,8b,qwen7b,mistral7b}.json` 重新计算；scale-up cells 来自 `multiseed_qwen32b.json` 和 `llama70b_int4_sp50.json`。