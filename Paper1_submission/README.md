# Paper 1 投稿包 (submission package)

**Paper 1** = stats-site pipeline 修正 + Thermo-Dual 方法 + 部署实测。
(MoE router-invariance 机制 → Paper 2;见上级目录 `拆分计划_SPLIT_PLAN.md`。)

## 目录结构

```
Paper1_submission/
├── README.md                  # 本文件:包状态 + 进度
├── recompute_main_table.py    # 可复现:从 ../diagnostics/results/*.json 重算诚实主表
├── main_table_honest.md       # 重算输出(人读)
├── main_table_honest.json     # 重算输出(机读)
├── data/                      # (预留)投稿用精简数据副本
└── Paper1_Draft.md            # (待写)收敛后的 P1 正文
```

## 进度

- [x] 建包
- [x] **主表重算成多 seed±σ**(`recompute_main_table.py`,可复现)
- [x] 叙事决策:**删 family rule,家族为王**(Dual-Abs = 低 σ 默认,Dual-Signed = 高均值变体)
- [x] 写 `Paper1_Draft.md`(删 changelog、降级 lead 为"受控测量非领域级 confounder"、MoE 移交 P2、C 压成一节、用诚实数字)
- [ ] 满血 baseline 实验(FLAP+bias-comp / LLM-Pruner)— 防拒,见拆分计划 §3
- [ ] 把现稿 §5.13/Appendix 的图表素材拷进 `data/`(投稿自包含)

## ⚠️ 重算暴露的关键事实(会改写故事)

现稿主表用 **seed=0**,而 seed=0 在 8B/Qwen-7B 上对 **Dual-Abs 偏高、对 Wanda 偏低**,
人为放大了 gap。诚实的 3-seed(42/123/7)结果:

| 模型 | 现稿(seed0)结论 | 诚实(3-seed)结论 |
| :-- | :-- | :-- |
| 8B | Dual-Abs 胜,−Wanda **+10.50** | **Dual-Signed 反超**;Dual-Abs−Wanda 仅 **+2.82** |
| Qwen-7B | Dual-Abs 胜(62.85) | **Dual-Signed 胜**(61.20 vs 60.08) |
| Mistral | Dual-Signed 胜 | Dual-Signed 胜(不变) |
| 1B | Dual-Abs 胜 | Dual-Abs 胜(不变,且 σ 最低) |

**后果:现稿"LLaMA-3/Qwen → Dual-Abs"的 within-family rule,在诚实 seed 下基本瓦解。**
诚实读法是:**Thermo-Dual 家族赢**;家族内 Dual-Signed 均值更高(3/4 模型)、但 σ 更大,
Dual-Abs 更稳(σ 全场最低)。"按 family 选 Dual-Abs/Dual-Signed" 这条规则站不住,需重写。

单 seed 放大表(seed0 − 3seed 均值)见 `main_table_honest.md` §B:8B Wanda **−6.01**、
8B Dual-Abs **+1.67**、Qwen-7B Dual-Abs **+2.77** —— 同一行里 Wanda 被压、Dual-Abs 被抬,
就是 +10.50 这个数的来源。
