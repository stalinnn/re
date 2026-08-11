# IME 论文研究总结

> **论文标题**: From Coverage to Coverage: Underwriting-Grade Upper Bounds for LLM Quality Verdicts
> **作者**: 徐明阳 (北京大学)
> **投稿期刊**: Insurance: Mathematics and Economics (Elsevier)

---

## 第一部分：我们的研究成果

### 1. 核心问题

**背景**：

- LLM 生成的代码/答案质量无法完美验证（Rice 定理证明这不可判定）
- 企业需要为 AI 错误买保险，但缺乏可定价的质量单位
- 现有测试套件不完备，质量判定存在残余假阳性

**我们的出发点**：

- 不试图判定"对错"（这是不可能的）
- 而是问：残余假阳性率能否给出**可标定的上界**？
- 这个上界能否**严格转化为保费**？

---

### 2. 主要贡献（五条）

#### C1 ○ 质量审计重述为共形覆盖问题

- 把质量判定问题转化为共形预测框架
- 绕开 Rice 不可判定性定理
- **地位**：综述性重述，非首创

#### C2 ○ 抗漂移上界构造

- 构造残余 FPR 上界 Û，带漂移退化率 Δ
- 基于加权共形预测理论（Barber 2023, Gibbs 2021）
- **地位**：复用已有理论

#### C3 △ 受限威胁模型下的对抗上界

- 特定威胁模型 T：白盒生成器在交付空间执行 argmax
- Union-bound 对抗界 + held-out 诚实负结果
- **地位**：收窄的新颖性（不声称首创对抗共形预测范式）

#### C4 ★ 承保桥定理（核心差异化）

**内容**：

```
质量审计上界 Û + 跨模型相关性 ρ̂ + 外生严重度分布
↓ (承保桥)
→ 分布鲁棒的保费 π̂
```

**技术细节**：

- 命题 4a：频率-规模正交（EL⊥ρ）
- 命题 4b：相关性单调抬尾（TVaR↑ρ）
- 命题 4c：低估 ρ 导致破产率驼峰
- 命题 4d：角点定理（sup 降为端点+argmax）
- **命题 4d-覆盖**：union-bound 覆盖率 Pr[真实π > π̂] ≤ α₁+α₂+α₃

**关键创新**：

- 三个不确定性源（频率/相关性/严重度）**无需独立性假设**
- 严格的有限样本覆盖保证
- 最强近邻（Chen 2026 对抗 CVaR）在尾部风险止步，未接保费

**地位**：真差异化，统计上界→精算保费的接缝，无正面占坑者

#### C5 △ Token 质量金融化框架

- 可承保上界接入可交易单位（数量+质量+价格+结算）
- 制度经济学包装：质量作为 hedonic 属性定价
- **原主张被推翻**：框架叙事已有人做（Trout 2026 蓝图）
- **修正后定位**：蓝图里 pricing 组件所缺的**可证部件**

---

### 3. 实验结果（真实数据标定）

#### 频率维度（已在真实数据上标定）✅

- **数据集**：SWE-bench Verified
- **标定结果**：Û = 0.245
- **解释**：残余假阳性率上界，带覆盖率保证

#### 相关性维度（代理估计）⚠️

- **跨模型任务级相关性**：ρ̂ = 0.77, CI [0.73, 0.83]
- **方法**：tetrachoric 相关性估计（二元边际 Gaussian copula）
- **诚实限制**：股票代理 0.62 实为偏低，真实值 0.77 高于代理

#### 严重度维度（外生输入）⚠️

- **状态**：不可频率标定（逼近 infinite-mean 边界）
- **判据**：离发散边界距离，非重尾整类
- **诚实限制**：运营风险 severities 通常更肥尾，方向不利

#### 漂移鲁棒性（单向）⚠️

- **测试**：2024→2023 按年份桶交叉验证
- **结果**：击穿 +0.214
- **诚实边界**：往好漂覆盖 / 往坏漂击穿（单向，非无条件）

#### 保费估计（800k Monte Carlo 路径，8 seeds）

- **π̂ 区间**：[448.76, 469.14]，中位 450.45
- **参数**：ρ_hi = 0.83
- **收敛控制**：surcharge spread 10.8pp → 3.9pp (200k → 800k)
- **诚实记录**：早期单 seed 点估计已撤回

---

### 4. 核心定理

**Theorem (命题 4d-覆盖)**：

给定三个不确定性源的置信水平 α₁, α₂, α₃，在假设 A3（severity 包含真实尾部）下：

```
Pr[真实保费 π > 估计保费 π̂] ≤ α₁ + α₂ + α₃
```

**意义**：

- 有限样本覆盖保证
- 无需假设三个不确定性源独立
- 条件于 A3（severity 外生，这是最软接缝）

---

### 5. 诚实负结果（Section 6，7 段）

我们明确标注了哪些成立、哪些不成立：

| 维度                         | 状态        | 说明                                 |
| ---------------------------- | ----------- | ------------------------------------ |
| **频率**               | ✅ 已标定   | 真实 SWE-bench 数据                  |
| **相关性**             | ⚠️ 代理   | 股票代理偏低，改用跨模型任务级估计   |
| **严重度**             | ❌ 外生     | 不可频率标定，infinite-mean 边界     |
| **漂移**               | ⚠️ 单向   | 往好漂覆盖，往坏漂击穿               |
| **对抗**               | ⚠️ 受限   | 仅在威胁模型 T 下成立，held-out 击穿 |
| **Severity breakdown** | ❌ 不可估计 | 早期点估计已撤回，仅报区间           |

**L2（最软接缝）**：

- Severity 是最软接缝，(A3) 不可频率标定
- 方向不利（α_min=1.5 偏乐观）
- 邻近险种（网络险）模型选择直接导致保费错定价（Peters 2023）

**L5（对抗覆盖边界）**：

- 对抗覆盖仅在威胁模型 T 上成立
- Held-out 每次击穿（诚实边界，非全空间覆盖）

**L6（漂移单向性）**：

- 漂移鲁棒性单向（往好漂覆盖 / 往坏漂击穿 +0.214）
- 非无条件覆盖

---

### 6. 我们的独特定位

**空白接缝**：

```
统计侧（共形预测）         精算侧（保险定价）
  有对抗上界 Û                有保费公式 π
  但从不接保费                但假设频率已知
           ↓                        ↓
           └────── 我们的桥 ─────────┘
                Û + ρ + severity → π̂
           （定理：有限样本覆盖保证）
```

**与现有工作的区别**：

- **保险侧共形**（Graziadei 2025, Hong 2026）：标定**索赔金额**（有历史分布）
- **我们**：标定**机器判决的残余 FPR**（对抗性，无历史损失分布）
- **AI 保险蓝图**（Trout 2026）：论证保费必须存在，但无定理
- **我们**：提供可证的 pricing 组件

---

### 7. 方法学骨架的三大支柱（来自 IME 已发表文献）

这是我们选择投 IME 的硬证据：

1. **Bäuerle & Müller 2006** (IME) — supermodular stochastic order→ 我们命题 4b（相关性单调抬尾）的地基
2. **Fröhlich & Weng 2018** (IME) — Solvency II 参数不确定性→ 全篇的方法论对照物
3. **Dhaene et al. 2002** (IME) — Comonotonicity
   → 最坏依赖结构

---

### 8. 可复现性

- **代码**：`underwriting_bridge.py` (52KB)
- **数据**：SWE-bench Verified
- **验证脚本**：`verify_breakdown_numbers.py` (7/7 GREEN)
- **Git hash**：464dafd
- **Monte Carlo 输出**：`breakdown_800k.json`, `ug0_800k.json`

---

## 第二部分：相关研究文献

### 一、共形预测及其对抗/在线扩展（统计侧）

#### 1. 经典共形预测

**Barber et al. 2023** — Conformal Prediction Beyond Exchangeability

- *The Annals of Statistics*, arXiv:2202.13415
- **贡献**：加权共形处理分布漂移，带覆盖损失控制
- **与我们的关系**：我们的命题 2（抗漂移上界）复用此理论

**Gibbs & Candès 2021** — Adaptive Conformal Inference Under Distribution Shift

- *NeurIPS*, arXiv:2106.00170
- **贡献**：自适应跟踪变化分布
- **与我们的关系**：在线适应的理论基础

**Clopper & Pearson 1934** — Confidence Limits for the Binomial

- *Biometrika*
- **贡献**：精确二项上界（低事件计数regime）
- **与我们的关系**：我们 Û 的区间估计器

#### 2. 共形风险控制

**Angelopoulos et al. 2022** — Conformal Risk Control

- arXiv:2208.02814
- **贡献**：从覆盖事件扩展到单调风险泛函
- **与我们的关系**：我们的 Û 是残余 FPR 的 CRC 实例

**Bates et al. 2021** — Distribution-Free, Risk-Controlling Prediction Sets

- *Journal of the ACM*
- **贡献**：分布自由风险控制集合
- **与我们的关系**：CRC 的基础框架

**Angelopoulos et al. 2021** — Learn then Test

- arXiv:2110.01052
- **贡献**：多重测试校准
- **与我们的关系**：校准程序的理论基础

#### 3. 2026 对抗性浪潮

**Chen et al. 2026** — Adversarially Robust Control of CVaR

- arXiv:2606.00320
- **贡献**：对抗性 CVaR 控制（via Rockafellar-Uryasev）
- **与我们的区别**：控制组合尾部风险，但**从不接保费**

**Kotte 2026** — When Can CRC Certify LLM Outputs?

- arXiv:2606.29054
- **贡献**：结构化生成的不可能界（当 μ>α 时必须弃权）
- **与我们的关系**：我们独立重新发现了这个界（§4.8 低达标率→Û 高）

**Yang et al. 2026** — Online Conformal with Adversarial Semi-bandit Feedback

- arXiv:2604.17984
- **贡献**：对抗半赌博臂反馈 + regret minimization

**Vaze 2026** — Simultaneous Coverage and Efficiency Guarantee

- arXiv:2607.26577
- **贡献**：在线共形的同时覆盖-效率保证

---

### 二、精算定价与参数不确定性（保险侧）

#### 1. 经典风险度量

**Artzner et al. 1999** — Coherent Measures of Risk

- *Mathematical Finance*
- **贡献**：相干风险度量公理化
- **与我们的关系**：我们的 TVaR 是相干的

**Acerbi & Tasche 2002** — On the Coherence of Expected Shortfall

- *Journal of Banking & Finance*
- **贡献**：Expected Shortfall = TVaR（连续条件下）
- **与我们的关系**：我们尾部项的理论基础

**Rockafellar & Uryasev 2000** — Optimization of CVaR

- *The Journal of Risk*
- **贡献**：CVaR 优化的线性规划表示
- **与我们的关系**：尾部风险量化

**Wang 2000** — Distortion Operators for Pricing

- *The Journal of Risk and Insurance*
- **贡献**：扭曲算子族（定价原则）
- **与我们的关系**：我们的资本加载是其一个点

#### 2. 相依结构与 Copula

**Gordy 2003** — Risk-Factor Model Foundation for Bank Capital Rules

- **贡献**：单因子 Gaussian copula（银行资本规则标准）
- **与我们的关系**：我们的相依模型

**Bäuerle & Müller 2006** — Stochastic Orders and Risk Measures

- *Insurance: Mathematics and Economics* ← **目标刊已发**
- **贡献**：Supermodular stochastic order（尾部单调性）
- **与我们的关系**：命题 4b 的地基

**Dhaene et al. 2002** — The Concept of Comonotonicity

- *Insurance: Mathematics and Economics* ← **目标刊已发**
- **贡献**：Comonotonicity = 可达最坏依赖
- **与我们的关系**：相依结构的上界

**Pearson 1900** — Tetrachoric Correlation

- **贡献**：二元边际相关性估计
- **与我们的关系**：我们的 ρ̂ 估计方法

#### 3. 参数不确定性

**Fröhlich & Weng 2018** — Reserve Risk under Parameter Uncertainty

- *Insurance: Mathematics and Economics* ← **目标刊已发**
- **贡献**：Solvency II 框架下参数不确定性传播
- **与我们的关系**：全篇的方法论对照物

**Shevchenko 2008** — Operational Risk Capital Charges

- **贡献**：运营风险资本金计算（带参数不确定性）
- **与我们的关系**：对照模板

**Lambrigger et al. 2007** — Bayesian Combination for Operational Risk

- **贡献**：内部/外部/专家数据的贝叶斯融合
- **与我们的关系**：数据来源异质性处理

**Hadley 2019** — Severity Distribution Selection for Operational Risk

- **贡献**：运营风险 severity 建模
- **与我们的关系**：我们复用这套机制（而非重新发明）

**Zhen et al. 2025** — Distributionally Robust Pricing via DRO

- **贡献**：现代 DRO 对偶理论
- **与我们的关系**：分布鲁棒定价框架

#### 4. 保险侧共形预测（新发现，推翻旧主张）

**Graziadei et al. 2025** — Conformal Prediction for Frequency-Severity Modeling

- arXiv:2307.13124
- **贡献**：共形预测应用于两阶段 frequency-severity 模型
- **关键区别**：标定**索赔金额**（有历史分布），我们标定**机器判决的残余 FPR**（无历史分布）

**Hong 2026** — Conformal Prediction of Future Insurance Claims

- arXiv:2503.03659
- **贡献**：索赔预测 + Solvency II 资本口径
- **关键区别**：同上，标定对象不同

**Manna et al. 2025** — Distribution-free Inference for Tweedie GLM

- arXiv:2507.06921
- **贡献**：保险侧共形（非一致性度量设计）
- **关键区别**：同上

#### 5. 网络保险与可保性

**Biener et al. 2015** — Insurability of Cyber Risk

- **贡献**：网络风险对照精算可保性标准
- **与我们的关系**：方法论模板

**Eling & Wirfs 2019** — Costs of Cyber Incidents

- **贡献**：真实事件数据上测量 severities
- **与我们的关系**：severity 数据积累的时间成本

**Xu et al. 2019** — Cyber Insurance Pricing under Dependence

- **贡献**：依赖结构下网络险定价
- **与我们的关系**：邻近险种对照

**Peters et al. 2023** — Cyber Loss Model Risk Translates to Premium Mispricing

- arXiv:2202.10588
- **贡献**：模型选择（重尾指数估计）→ 保费错定价
- **与我们的关系**：L7（severity breakdown）的直接先例

#### 6. Infinite-mean 边界

**Nešlehová 2006** — Infinite-Mean Models and the LDA

- **贡献**：无穷均值下随机聚合反常行为
- **与我们的关系**：我们 severity 不可估计的理论基础（文献太老）

**Vincent 2025** — One Basket and Diversification Failure

- arXiv:2507.16265
- **贡献**：证实无穷均值聚合下分散化效应可反号
- **与我们的关系**：补充近作，示该区制是活跃研究线

---

### 三、AI 保险栈与制度框架（C5 相关）

#### 1. 框架蓝图（推翻 C5 独占性）

**Trout et al. 2026** — Underwriting the Agent Economy: Blueprint for an AI Insurance Stack

- arXiv:2607.11999, 13+ 作者（Koyejo, Casper, Brundage, Botvinick, McGregor 等）
- **贡献**：八组件含 pricing / catastrophe modeling / monitoring；明确点名"foundation model 集中 → 相关损失"（= 我们的 ρ 轴）与"传统精算跟不上 AI 迭代"
- **与我们的关系**：**推翻 C5 独占性**，框架叙事已占；我们提供的是 pricing 组件所缺的**可证部件**

**Zhu 2026** — Insurance of Agentic AI

- arXiv:2606.05449
- **贡献**：精算框架（exposure / scenario / dependency / accumulation），类比网络险演化
- **与我们的关系**：方向同构但无定理

**Ge & Zhu 2023** — AI Liability Insurance for Diagnostic Systems

- arXiv:2306.01149
- **贡献**：E-diagnosis 系统责任保险 + moral hazard 层
- **与我们的关系**：我们 moral hazard 段的直接前驱；他们在这一维上比我们靠前

#### 2. 信息经济学经典

**Akerlof 1970** — The Market for Lemons

- **贡献**：质量不对称 → 市场崩溃
- **与我们的关系**：柠檬市场理论，质量不可观测

**Spence 1973** — Job Market Signaling

- **贡献**：信号理论
- **与我们的关系**：高成本信号的可信性

**Rothschild & Stiglitz 1976** — Equilibrium in Competitive Insurance Markets

- **贡献**：信息不对称下保险均衡
- **与我们的关系**：承保 LLM 输出的经典类比

**Nelson 1970** — Information and Consumer Behavior

- **贡献**：搜寻品 vs 体验品
- **与我们的关系**：LLM 交付物是 credence good（信任品）

**Darby & Karni 1973** — Free Competition and the Optimal Amount of Fraud

- **贡献**：信任品 = 买家永远无法验证质量
- **与我们的关系**：Rice 定理 + credence good

**Rosen 1974** — Hedonic Prices and Implicit Markets

- **贡献**：按可测量属性定价
- **与我们的关系**：Û 是缺失的 hedonic quality attribute

**Lizzeri 1999** — Information Revelation and Certification Intermediaries

- **贡献**：认证中介的最优披露是粗粒度的
- **与我们的关系**：我们的 Û 单数字报告继承此失效模式（Section 6 承认）

**Strausz 2005** — Honest Certification and the Threat of Capture

- **贡献**：被审计方付费的中介易被俘获
- **与我们的关系**：继承的失效模式，不逃避

**Dranove & Jin 2010** — Quality Disclosure and Certification: Theory and Practice

- **贡献**：实证验证披露与认证的失败模式
- **与我们的关系**：经验证据

**Holmström 1979** — Moral Hazard and Observability

- **贡献**：道德风险理论
- **与我们的关系**：保费单调于 Û，但未建模生成方最优反应

**Grossman 1981** — The Informational Role of Warranties

- **贡献**：质保作为信号
- **与我们的关系**：完整处理需此机制（未做）

**Shapiro 1983** — Premiums for High Quality Products as Returns to Reputations

- **贡献**：声誉租金使质量自我实施
- **与我们的关系**：完整处理需此机制（未做）

---

### 四、可扩展监督与可验证推理

**Irving et al. 2018** — AI Safety via Debate

- **贡献**：辩论范式（弱验证者监督强生成器）
- **与我们的关系**：judge 层次结构的背景

**Christiano et al. 2018** — Iterated Amplification

- **贡献**：迭代放大
- **与我们的关系**：可扩展监督背景

**Burns et al. 2023** — Weak-to-Strong Generalization

- **贡献**：弱模型监督强模型
- **与我们的关系**：改进判决质量，但**不标定残余 FPR**

**Kirchner et al. 2024** — Prover-Verifier Games for Legibility

- **贡献**：证明者-验证者博弈
- **与我们的关系**：判决层次，但无承保桥

**Kang et al. 2022** — zkML: Verifiable Machine Learning

- **贡献**：零知识证明 + ML（证明计算正确执行）
- **与我们的关系**：计算正确性 ≠ 语义正确性（Rice 定理管不了）

**Rice 1953** — Classes of Recursively Enumerable Sets

- **贡献**：Rice 定理（语义性质不可判定）
- **与我们的关系**：核心不可能性结果

**Weyuker 1982** — On Testing Non-Testable Programs

- **贡献**：程序不可测性
- **与我们的关系**：测试完备性不可达

**Goldreich et al. 1998** — Property Testing

- **贡献**：性质测试（近似 + 查询有界）
- **与我们的关系**：放松精确判定

---

### 五、实证基准

**Jimenez et al. 2024** — SWE-bench: Can Language Models Resolve Real GitHub Issues?

- **贡献**：真实软件工程任务基准，区分 `generated` / `resolved`
- **与我们的关系**：我们的频率维度标定数据集

---

### 六、算法与学习理论

**Freund & Schapire 1997** — A Decision-Theoretic Generalization of Online Learning and the Hedge Algorithm

- **贡献**：Hedge（指数权重）算法
- **与我们的关系**：我们的自适应判据探针（no-regret → coverage）

---

## 总结对比

| 维度                  | 现有工作                   | 我们的贡献                              |
| --------------------- | -------------------------- | --------------------------------------- |
| **共形预测**    | 统计覆盖、对抗上界         | ✅ 复用（C1-C3）                        |
| **精算定价**    | 参数不确定性、相依结构     | ✅ 复用机制                             |
| **保险×共形**  | 标定索赔金额（有历史分布） | ✅ 标定机器判决残余 FPR（无历史分布）   |
| **AI 保险框架** | 蓝图（论证必要性）         | ✅ 定理级 pricing 组件                  |
| **统计→保费**  | **空白**             | ★ 承保桥定理（C4）                     |
| **覆盖保证**    | 分别在统计侧或精算侧       | ★ union-bound 端到端覆盖（无需独立性） |

---

## 文献统计

- **总参考文献**：58 条
- **目标刊 IME 已发表**：3 条（Bäuerle-Müller 2006, Fröhlich-Weng 2018, Dhaene 2002）
- **2026 最新**：7 条（Chen, Kotte, Yang, Vaze, Trout, Zhu, Hong）
- **推翻旧主张**：2 条（Trout 2026 蓝图, Graziadei 2025 保险共形）
- **未闭合缺口**：IME/ASTIN/NAAJ/SAJ 非 arXiv 存量未查到

---

**文档生成时间**: 2026-08-10
**数据来源**: `/root/phaser/金融/承保桥双轴/submission_IME/`
**验证状态**: 7/7 GREEN, 58/58 refs in bbl, 0 error
