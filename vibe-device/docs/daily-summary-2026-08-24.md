# 工作总结 2026-08-24

## 完成项

### 1. 四模块合并（5 次 commit，+960/-1650 行）
- 几何提取、跨域验证、外壳生成、契约生成全部合并到共享模块
- 检出率全程保持：声控灯 36/36，温湿度 27/27
- Oracle 锚定两实例发现并修复/标注，测量重锚定代价 1/5
- 技术债还清：`spec_validators` 改回 callable

### 2. 两轮查重（~900 agent 调用，~85 万 token）
**结果**：4 维度全 occupied，3 个窄口
- LLM+约束求解 = IEEE ICLAD 会议 CFP，不是贡献
- 三产物生成 = Echidna SCF 2019 已做（需读全文确认核验）
- Coupled Validation Failure = RefEvo 2604.24218（但机制不同：采样幻觉 vs 确定性数据流）
- 剩余窄口：可判定静态溯源谓词 + 磁盘注入 harness + 手写 vs 生成锚定率对比

**必引文献 9 项**：Canedo/GateTruth/RefEvo/SLR/Echidna/pcbGPT/PCBSchemaGen/Self-Repair Trap/Building to the Test

### 3. I2C 生成器原型（~110 行，核心 70 行）
**匹配度 100%**：生成版与手写 temp_display 的 6 器件、5 网络、全部连接完全相同
- 拓扑规则成功提取并编码
- 自研生成器路线确认可行
- 报告：[docs/generator-prototype-validation.md](generator-prototype-validation.md)

### 4. 第三设备规约设计
- BMP280（I2C 气压传感器）+ WS2812（GPIO 数据）
- 混合拓扑：测试生成器组合规则能力
- Spec: [spec/pressure_light.yaml](../spec/pressure_light.yaml)

### 5. 项目文档重构
- [docs/project-status-2026-08-24.md](project-status-2026-08-24.md)：现状、研究汇总、工程/科研计划、决策树、风险
- 工程目标与科研主张分轨，优先级明确

## 进行中

### Echidna 全文获取（workflow 后台，预计 5-15 分钟）
5 条路径：Semantic Scholar PDF → Google Scholar → ProQuest 论文 → 引用论文 → ResearchGate

**关键问题**：
1. 有无产物核验？（abstract 未提 validation/verification/oracle）
2. "complete and valid" 是搜索约束还是事后检查？
3. 几何是封闭外壳还是底盘？
4. 固件生成范围？
5. 有无多域漂移/不一致的失败模式讨论？

## 下一步（按顺序）

### 1. 等 Echidna 结果（今晚）
- 如果有核验：产物级差异点缩小，重新框主张
- 如果无核验："生成 + 验证"组合仍有价值

### 2. 扩展生成器支持 GPIO（明天，~2 小时）
- 添加 GPIO 输出链规则（参考 voice_lamp 的 MOSFET + LED）
- 生成 pressure_light 电路
- 验证 I2C + GPIO 组合规则是否工作

### 3. 第三设备全流程（明天-后天，1-2 天）
- 手写 PCB 布局（或用 atopile 如果生成器卡住）
- 生成固件契约
- 生成外壳（已有 enclosure.py）
- 跨域验证 + mutation benchmark

### 4. 评估与决策（后天）
- 如果第三设备成功：继续自研路线，考虑第四、第五设备
- 如果泛化失败：分析原因，决定是修复还是转 atopile 集成
- 如果成本 > 收益：停在三设备，写论文或开源

## 风险跟踪

| 风险 | 当前状态 |
|---|---|
| 生成器匹配度低 | ✅ **已消除**：100% 匹配 |
| Echidna 有产物核验 | ⏳ 等全文 |
| 第三设备 mutation 检出率<20/27 | ⏳ 未测试 |
| atopile 布局不成熟 | ⏸️ 已选自研路线，暂不相关 |
| 科研口太窄发不了顶会 | ⏸️ 接受工程型场地或不发 |
| N=2 抽象在 N=3 崩溃 | ⏳ 第三设备是测试 |

## 数据

- 代码变化：+960/-1650 行（净减 690 行）
- Commit: 5 次
- 查重 token: ~850k
- 检出率保持：36/36 (B0), 27/27 (B0)
- 生成器匹配度：100% (6 parts, 5 nets, 0 diff)

## 决策记录

1. **工程优先于科研**：做出来、能用 > 找窄口发顶会
2. **自研生成器路线**：原型验证成功，继续
3. **不强行形式化**：静态谓词等第二个锚定实例出现再做
4. **术语纪律**：用社区的词（source of authority / consistency checking），不造新词
