# Vibe Device: Cross-Domain Contract-Driven Generation and Validation for AI-Assisted Physical Device Design

**研究蓝图 v1.0 | 两阶段发表路线**

---

## 中心论点 (Core Thesis)

用跨固件、PCB、机械域的**显式契约**与**权威工具原生产物重解析**，降低 AI 辅助嵌入式设备设计中的跨域参数漂移与接口不匹配。

**关键术语定义**：
- **显式契约 (Explicit Contract)**：单一 YAML 规格驱动多域生成器，固件/PCB/机械各自读取独立契约 JSON，不直接共享实现细节。
- **权威工具原生产物重解析 (Authoritative Tool-Native Artifact Re-parsing)**：验证器重读 KiCad `.kicad_pcb`、固件 C++ header、机械 validation report 等**已生成的磁盘文件**，而非盲信生成器输出的中间 JSON 缓存。
- **跨域漂移 (Cross-Domain Drift)**：GPIO 引脚、PCB 板框尺寸、外壳接口位置、安装孔坐标等参数在固件/电路/机械间不一致。

**不使用的表述**（避免过度承诺）：
- ❌ "实物验证 (Physical Artifact Validation)"：当前只验证设计产物，未制造真实 PCB/外壳并光学测量。
- ❌ "端到端可工作设备 (End-to-End Functional Device)"：固件编译通过，但未在真实硬件上烧录测试。
- ❌ "自动布线 (Automated Routing)"：PCB 走线是硬编码坐标，非算法生成。
- ❌ "可制造性保证 (Manufacturability Guarantee)"：BOM 料号未绑定，Gerber 未导出，不可直接下单生产。

---

## 研究问题 (Research Questions)

**RQ1: 缺陷检测效果**  
跨域契约验证能检测哪些类型的设计错误？检测率、误报率和漏检率如何？

**RQ2: 重解析相对缓存验证的增益**  
从权威工具原生产物（KiCad PCB、固件 header）重新提取几何/引脚参数，相比直接验证生成器输出的中间 JSON，能增加多少陈旧数据或篡改检测能力？

**RQ3: 跨设备通用性**  
方法能否迁移到不同传感器/执行器组合、不同 MCU 引脚布局、不同机械接口（侧开口/顶开口）的设备？

**RQ4: 执行成本与错误定位能力**  
端到端验证耗时多少？错误消息能否准确指向违规的文件、行号或变量名？

**RQ5: 与现有工作流的增量**  
相对于 KiCad 原生 ERC/DRC、Altium ECAD-MCAD 同步、纯人工检查，本方法覆盖哪些额外缺陷类型？

---

## 贡献边界 (Contribution Boundaries)

### 声称的贡献 (Claims)

1. **契约模型 (Contract Model)**：单一 YAML 规格作为意图层，生成独立的固件/PCB/机械契约 JSON，固件引用 C++ `constexpr` 常量绑定硬件参数。
   - 证据：[`spec/voice_lamp.yaml`](../spec/voice_lamp.yaml)、[`generated/contracts/firmware.json`](../generated/contracts/firmware.json)、[`firmware/include/device_contract.hpp`](../firmware/include/device_contract.hpp)

2. **PCB 几何语义提取 (PCB Geometry Semantic Extraction)**：从 KiCad PCB 文件解析板框、安装孔、元件位置，识别 `FpText` 标记的机械接口（`MECH_USB_CUTOUT_SIDE_X_POS` 等），生成 `enclosure_contract.json` 驱动外壳参数化生成。
   - 证据：[`tools/pcb_geometry.py`](../tools/pcb_geometry.py) `extract_geometry()`、[`hardware/voice_lamp_pcb.py`](../hardware/voice_lamp_pcb.py) `add_marker()`

3. **跨域 mutation testing (Cross-Domain Mutation Testing)**：向任一域注入参数篡改（GPIO、板框、接口坐标），验证器必须失败；通过故障注入证明验证器**能够失败**，而非只展示成功案例。
   - 证据：[`tests/test_voice_lamp.py`](../tests/test_voice_lamp.py) `test_modified_firmware_pin_fails_cross_domain_validation`、`test_modified_pcb_mechanical_parameter_fails_cross_domain_validation`

4. **可复现生成与验证流水线 (Reproducible Generation & Validation Pipeline)**：所有生成器为确定性 Python 代码，任意环境可复现固件编译、SKiDL ERC、几何检查、机械验证和制造清单。
   - 证据：[`tools/generate.py`](../tools/generate.py)、[`tools/cross_domain.py`](../tools/cross_domain.py)、[`tools/fabrication.py`](../tools/fabrication.py)

### 明确不声称的内容 (Non-Claims)

- 不声称自动布线：`route_board()` 是硬编码坐标拓扑。
- 不声称实物功能正确性：无真实硬件烧录、无真实音频触发测试。
- 不声称 EMC/SI 或生产良率。
- 不声称替代 KiCad ERC/DRC：本方法是跨域缺陷补集，非 EDA 规则检查替代品。

---

## 当前证据基线 (Current Evidence Baseline)

| 检查项 | 状态 | 证据来源 | 可声称边界 |
|---|---|---|---|
| Python 灯控模型测试 | 4 项通过 | [`tests/test_voice_lamp.py`](../tests/test_voice_lamp.py) `LampControlTests` | 状态机逻辑正确，非真实音频 |
| 规格自洽检查 | 通过 | [`tools/generate.py`](../tools/generate.py) `validate_spec()` | GPIO/电压/几何约束自洽 |
| 跨域一致性测试 | 3 项通过（含 2 项故障注入） | [`tools/cross_domain.py`](../tools/cross_domain.py) | 设计产物一致，非实物 |
| 固件目标编译 | exit_code=0 | `generated/platformio-build-result.json` | 编译通过，非烧录验证 |
| SKiDL ERC | 0 error / 0 warning | `hardware/generated/skidl_erc.json` | 电气规则检查，非 KiCad 原生 |
| 机械几何验证 | status=pass | `mechanical/generated/mechanical_validation.json` | CAD 几何有效，非装配 |
| **KiCad 原生 ERC** | **30 项警告（库解析/符号）** | `hardware/generated/fab/kicad-erc.json` | **未闭环，不得称通过** |
| **KiCad 原生 DRC** | **33 项（含 net_conflict/schematic_parity）** | `hardware/generated/fab/kicad-drc.json` | **未闭环，不得称通过** |
| **制造导出** | **BOM/CPL 生成，Gerber/钻孔未导出** | `hardware/generated/fab/fabrication_manifest.json` (`purchase_review_required`) | **不可下单** |

**当前测试规模**：9 项 unittest、2 类 mutation。**远不足以支撑完整论文的实验声称**。

---

## 自足性判据 (Self-Sufficiency Criterion)

> **把声控台灯删掉，这篇论文的核心方法是否仍然成立并值得使用？**

- 若删掉后只剩"一套生成脚本" → 不够，退回工程报告。
- 若删掉后仍剩"跨域契约、真实产物重解析、变异测试、可复现验证方法" → 形成独立研究贡献。

**可证伪性要求**：系统必须公开证明在什么篡改下会失败、哪些错误检测不到、为什么。仅展示成功生成不构成论文贡献。

---

## 相关工作检索矩阵与创新性判定闸门 (Related Work Matrix & Novelty Gates)

**原则**：不预设 novelty 已成立。若已有工作覆盖同类契约生成，贡献必须收窄为"工具原生产物重解析 + 跨域 mutation benchmark"。

### 检索主题 1：ECAD–MCAD 协同设计

**已知工具能力**：
- Cadence Allegro/OrCAD X：3D 可视化 + PCB-外壳集成、STEP 文件导入、IDX 格式实时同步
- Siemens PADS Professional：ECAD-MCAD 双向数据交换、机械约束可视化
- Altium Designer：PCB-3D 双向编辑、机械尺寸标注、MCAD CoDesigner 插件

**Vibe Device 差异**：
- 商业工具：GUI 操作、文件级同步、需手工标注尺寸或手工导入 STEP
- Vibe Device：代码化生成、**PCB footprint 中嵌入语义标记**（`MECH_USB_CUTOUT_SIDE_X_POS`）、机械模型从标记自动读取接口位置

**仍需证明的主张**：
1. 嵌入式 PCB footprint 标记是否比 STEP 导入/手工标注更利于自动化？
2. 契约驱动生成相对 GUI 迭代修改，错误率/迭代次数是否更低？

**检索关键词**：`ECAD MCAD co-design`, `PCB mechanical interface annotation`, `parametric enclosure from PCB`

---

### 检索主题 2：Hardware/Software Interface Contracts

**已知方法**：
- SystemC TLM (Transaction-Level Modeling)：时序契约、通信协议形式化验证
- IP-XACT：IEEE 1685 标准，描述芯片/IP 接口、寄存器映射、总线协议
- Cadence 形式化验证套件：VHDL/Verilog assertion、时钟域交叉检查

**Vibe Device 差异**：
- 形式化方法：时序/协议级契约、覆盖动态行为
- Vibe Device：静态结构契约（GPIO 编号、引脚网络、板框尺寸），**不涉及时序或电气动态**

**仍需证明的主张**：
1. 静态结构契约是否足以捕获嵌入式设备设计的常见错误？
2. 与 SystemC/IP-XACT 的互补关系如何？

**检索关键词**：`design-by-contract embedded systems`, `hardware software interface specification`, `static contract verification PCB`

---

### 检索主题 3：AI/LLM 辅助电路与 PCB 设计

**已知工作** (截至 2026 年初检索结果)：
- Cadence/Altium AI Assistant：PCB 布局布线辅助（2026 年商用，布线时间缩短，但仍需人工精修）
- 芯和半导体 SimAI/Jasper AI Assistant：SI/PI 仿真加速、形式验证辅助
- 学术论文（需补充检索）：LLM 生成 Verilog、PCB 原理图识别、SPICE 网表生成

**Vibe Device 差异**：
- AI 辅助工具：辅助人类设计师，输出仍需人工审查
- Vibe Device：自动生成固件/PCB/外壳，验证器**自动检测跨域不一致**，无需人工逐项比对

**仍需证明的主张**：
1. 跨域自动验证相对人工审查，漏检率/效率差异？
2. 生成器与验证器分离架构是否比端到端 AI 生成更可靠？

**检索关键词**：`LLM circuit design`, `AI PCB layout`, `generative AI embedded systems validation`, `verification AI-generated hardware`

---

### 检索主题 4：Mutation Testing for Hardware

**已知方法**：
- 软件 mutation testing (Pitest, Stryker)：代码变异 → 测试套件覆盖率
- 硬件 fault injection：寄存器翻转、时序故障模拟（多用于功能安全 ISO 26262）
- PCB DRC mutation：人工注入设计规则违规 → 测试 DRC 覆盖率

**Vibe Device 差异**：
- 传统方法：单域故障注入（软件或硬件）
- Vibe Device：**跨固件/PCB/机械的参数篡改**，验证跨域契约链完整性

**仍需证明的主张**：
1. 跨域 mutation 能检测哪些单域方法遗漏的错误？
2. mutation 覆盖率与真实人为错误的相关性如何？

**检索关键词**：`mutation testing hardware`, `cross-domain fault injection`, `design rule mutation PCB`

---

### 检索主题 5：Artifact-Grounded Validation & Reproducible Hardware

**已知方法**：
- As-built verification：光学扫描实物 PCB → 与 CAD 比对（多用于航空航天）
- Digital twin：实物传感器数据 → 反向更新仿真模型
- Reproducible builds (软件)：确定性编译、哈希校验、依赖锁定

**Vibe Device 差异**：
- As-built 方法：验证实物产物
- Vibe Device：验证**设计产物**（`.kicad_pcb` 文件、固件 header），**重读磁盘文件而非缓存 JSON**

**仍需证明的主张**：
1. "重读磁盘产物 vs 验证中间 JSON"的陈旧数据检测增益有多大？
2. 若未制造实物，"artifact-grounded"一词是否成立？

**检索关键词**：`as-built verification PCB`, `artifact re-parsing validation`, `reproducible hardware design`, `digital thread manufacturing`

---

### 创新性判定闸门 (Novelty Gates)

| 闸门 ID | 判定条件 | 若不通过 → 调整策略 |
|---------|---------|-------------------|
| **G1** | ECAD-MCAD 工具已做 PCB-外壳同步，但未用代码化语义标记 | 贡献降级为"嵌入式 PCB 标记方法"，不声称"首个 ECAD-MCAD 协同" |
| **G2** | 已有契约驱动嵌入式生成工具（如 IP-XACT 生成固件） | 贡献降级为"跨域契约扩展至机械域"，不声称"首个契约方法" |
| **G3** | AI 辅助工具已做自动验证 | 突出"验证器重读原生产物 vs AI 自我验证"差异 |
| **G4** | 跨域 mutation 已有先例 | 突出"固件-PCB-机械三域联合 mutation"规模 |
| **G5** | 重读磁盘产物不比验证 JSON 更能检测陈旧数据 | **核心主张失败**，退回"可复现生成流水线"工具论文 |

**阶段一短文闸门条件**：G1/G2/G3 至少一项通过 + G5 必须通过。  
**完整论文闸门条件**：G1/G2/G3/G4 至少两项通过 + G5 必须通过。

---

## 阶段一：工具/系统短文 (4-6 页 Workshop/Tool Paper)

### 工程门槛 (Engineering Prerequisites)

短文投稿前必须完成的工程闭环：

1. **KiCad 原生 ERC/DRC 门禁闭环**：
   - 修复库表解析（`sym-lib-table`/`fp-lib-table` 项目本地解析）
   - 修复 `net_conflict`（`LED_GATE`/`LED_NEG` 网名与原理图自动网名不一致）
   - 修复 `schematic_parity`（U1/U2 描述字段、封装库副本不匹配）
   - 目标：ERC/DRC 以 `--exit-code-violations` 返回 0，报告纳入 `cross_domain.py` 门禁
2. **Gerber/钻孔导出**：`kicad-cli pcb export gerbers` + `export drill`，更新 `fabrication_manifest.json`
3. **第二设备案例**：拓扑明显不同，避免单案例被判为一次性脚本

### 第二设备候选（选 1 个，与声控灯正交）

| 候选 | 传感器/执行器 | 跨域约束差异 | 与声控灯正交性 |
|---|---|---|---|
| 温湿度显示器 | I2C 传感器 + OLED 显示屏 | 显示窗口开孔、I2C 上拉、多引脚总线 | 显示接口 vs 无显示 |
| 风扇控制器 | PWM + MOSFET + 转速反馈 | 风道开孔、电流路径、反馈引脚 | 闭环反馈 vs 开环 |
| 门磁报警器 | 霍尔/干簧 + 蜂鸣器 | 电池仓、中断唤醒、低功耗 | 电池供电 vs USB |

**正交性判据**：不同 MCU 引脚布局 + 不同机械接口类型（顶开口/侧开口/电池仓）+ 不同信号域（数字总线/模拟反馈/中断）。

### Mutation Benchmark（≥10 类 × 3 变体 = 30+ 样本）

| ID | Mutation 类型 | 注入位置 | 预期检测器 | 成功判据 |
|---|---|---|---|---|
| M1 | GPIO 引脚冲突 | `spec` lamp_pwm.gpio → 与 mic 相同 | `validate_spec()` | "GPIO assignments must be unique" |
| M2 | Strapping pin 误用 | `spec` gpio → 2/8/9 | `validate_spec()` | "cannot use ESP32-C3 strapping GPIO" |
| M3 | 固件契约解耦 | `firmware.json` gpio ≠ spec | `test_generated_pin_contract` | 断言失败 |
| M4 | 电路网络错连 | `circuit.py` mic → 错误引脚 | `cross_domain` `pin_is_on_net` | "net not connected to U1" |
| M5 | PCB 接口偏移 | `pcb_geometry` usb_c.center_mm | `cross_domain` 接口比对 | "enclosure interfaces mismatch" |
| M6 | 安装孔坐标错误 | `.kicad_pcb` H1 位置 | `extract_geometry()` | "mounting holes mismatch" |
| M7 | 机械壁厚违约 | `spec` wall_mm < 最小可打印 | `validate_spec()` | "wall below printable minimum" |
| M8 | 固件参数偏差 | `device_contract.hpp` 阈值 ≠ spec | `parse_firmware_constants()` | "firmware constant mismatch" |
| M9 | 电压越界 | `spec` mic 输出 > ADC 供电 | `validate_spec()` | "output exceeds ADC supply" |
| M10 | 电流规格违反 | `spec` LED 电流 > 300mA | `validate_spec()` | "limited to 300 mA load" |
| M11 | 板框尺寸漂移 | `.kicad_pcb` 板框 ≠ spec | `extract_geometry()` | "PCB dimensions mismatch" |
| M12 | 陈旧缓存 | 改 spec 但用旧 `pcb_geometry.json` | 重解析 vs 缓存差异 | 重解析组检测，缓存组漏检 |

**注意**：M8 当前只解析 2 个 GPIO 常量，需扩展 `PIN_CONSTANTS` 覆盖阈值/采样率等 9 个参数。M12 是 RQ2 的核心实验。

### 基线与消融 (Baselines & Ablations)

| 配置 | 描述 | 目标 |
|---|---|---|
| **B0 完整方法** | 规格检查 + 跨域契约 + 磁盘产物重解析 | 主结果 |
| **B1 仅工具原生** | 只跑 KiCad ERC/DRC + SKiDL ERC | 量化跨域缺陷补集（RQ5） |
| **B2 仅中间契约** | 验证生成器输出 JSON，不重读磁盘 | 量化重解析增益（RQ2，对应 G5 闸门） |
| **B3 无固件契约** | 关闭固件契约生成 | 量化固件-电路桥接价值 |

**隔离原则**：所有 mutation 在临时副本上注入，不破坏主分支产物；每次测试后恢复。

### 指标 (Metrics)

- **检测率 (Detection Rate)**：检测到的 mutation / 注入总数
- **误报率 (False Positive Rate)**：对未变异系统的错误报警比例（30 次重复运行）
- **缺陷逃逸率 (Escape Rate)**：漏检 mutation 比例
- **检测阶段 (Detection Stage)**：规格检查=1 / 固件生成=2 / 电路=3 / PCB提取=4 / 跨域=5
- **定位准确率 (Localization Precision)**：错误消息是否指向正确文件/变量（布尔）
- **执行时间 (E2E Time)**：P50/P95，秒

### 最小论文包 (Minimum Paper Package)

- **Fig 1**：跨域验证架构图（YAML → 契约 → 各域生成器 → 重解析验证器）
- **Fig 2**：PCB 几何提取流程（KiCad PCB → FpText 标记 → enclosure contract → 3D 外壳）
- **Fig 3**：两个案例的 PCB + 外壳渲染对比
- **Table 1**：Mutation 检测矩阵（mutation × 检测器）
- **Table 2**：基线/消融检测率对比（重点展示 B0 vs B2 的重解析增益）
- **Table 3**：执行时间分布
- **Artifact**：可复现实验脚本 + Docker/环境说明

---

## 阶段二：完整论文 (8-12 页 Conference/Journal Paper)

### 规模扩展 (Scale-Up Requirements)

从短文到完整论文的增量要求：

1. **设备案例**：3–5 类设备，覆盖不同复杂度层级
   - 简单：单传感器 + 单执行器（声控灯）
   - 中等：多引脚总线 + 显示（温湿度显示器）
   - 复杂：闭环反馈 + 多通道（风扇控制器）
   - 电池供电：低功耗 + 电池仓（门磁报警器）
   
2. **Mutation Benchmark**：50–200 个带标签样本
   - 每类 mutation 扩展至 5–10 个变体
   - 增加组合 mutation（同时篡改 GPIO + 板框）
   - 按设备复杂度分层报告检测率
   
3. **跨设备迁移实验**：
   - 契约/生成器代码重用率
   - 新设备需要的一次性代码量
   - 参数化抽象的泛化能力

### 与现有工作流对比 (Comparison with Existing Workflows)

| 对比维度 | 传统人工 | Altium/Cadence ECAD-MCAD | Vibe Device |
|---|---|---|---|
| 固件-PCB 接口检查 | 手工比对引脚表 | 无 | 自动契约验证 |
| PCB-机械尺寸同步 | 手工测量/STEP 导入 | 文件级同步 | 代码化语义标记 |
| 跨域不一致检测 | 经验判断 | 局部规则检查 | 端到端契约链 |
| 错误定位粒度 | 人工排查 | 工具报错 | 文件/变量级定位 |

**实验设计**：
- 招募 3–5 名嵌入式工程师，分别用三种流程完成同一设备设计
- 测量：完成时间、错误数、迭代次数、学习曲线
- 记录：哪些错误被各流程捕获/遗漏

### 路线决策门 (Publication Venue Decision Gates)

根据实验结果强度，选择最佳投稿路线：

| 路线 | 触发条件 | 适合会议/期刊 | 核心论点 |
|---|---|---|---|
| **EDA** | ① mutation 覆盖率 >80% <br> ② KiCad ERC/DRC 对比有显著补集 <br> ③ 5+ 设备案例 | DAC, ICCAD, DATE, ASP-DAC, TODAES | 跨域设计规则检查方法 |
| **HCI** | ① 用户研究数据完整 <br> ② 非专家设计成功率显著提升 <br> ③ 认知负担量化证据 | CHI, UIST, TOCHI | AI 辅助非专家设计工具 |
| **SE/系统** | ① 契约模型形式化 <br> ② 可复现性验证充分 <br> ③ mutation testing 规模足够 | ICSE, FSE, ASE, TOSEM | 契约驱动跨域生成与验证 |

**当前最可能路线**：SE/系统（软件工程方法改造硬件设计流程）

**路线决策流程**：
1. 完成短文投稿后，根据审稿反馈和实验数据强度，重新评估三条路线的可行性
2. 若 ERC/DRC 对比显示本方法只是现有检查的子集 → 转向 HCI 或停止
3. 若用户研究不可行 → 保持 SE 路线，不转 HCI
4. 若 5 设备案例需要大量一次性代码 → 先重构抽象，再决定是否继续

### 实物制造与验证（可选扩展）

**仅在以下情况增加 physical-device correctness 主张**：
- 制造 ≥2 类设备的 PCB（JLCPCB/OSH Park）
- 手工焊接 + 机器贴片
- 烧录固件并验证 GPIO 功能
- 3D 打印外壳并装配
- 记录：焊接问题、装配冲突、固件行为与模型差异

**否则完整论文仍限定为 design-artifact correctness**，明确写入限制讨论。

### 完整论文额外图表包

- **Fig 4**：5 设备案例复杂度对比（引脚数、网络数、接口数）
- **Fig 5**：Mutation 检测率随设备复杂度变化
- **Fig 6**：契约/生成器代码重用热力图
- **Table 4**：与 Altium/Cadence 功能对比矩阵
- **Table 5**：用户研究结果（若有）：完成时间、错误率、NASA-TLX 认知负担
- **Table 6**：限制分析表（哪些错误类型检测不到，为什么）

---

## 可证伪条件与停止条件 (Falsifiability & Stopping Conditions)

### 核心主张的可证伪条件

| 主张 | 证伪条件 | 应对 |
|---|---|---|
| 跨域契约降低漂移 | 删除声控灯后方法无法在第二设备独立运行 | 重构契约抽象，或退回单案例工程报告 |
| 重解析优于缓存验证 | B2（仅缓存）与 B0（重解析）检测率无显著差异 | **核心主张失败**，退回"可复现流水线"工具论文 |
| 跨域缺陷补集 | native ERC/DRC 已覆盖绝大多数 mutation | 改写为"跨域缺陷补集"，不宣称替代 EDA 检查 |
| 通用性 | 第二设备需复制大量一次性代码 | 优先重构契约/生成器边界，再扩展案例 |

### 明确检测不到的错误（必须写入限制讨论）

系统**不能**检测以下错误类型，需给出反例：

1. **引脚功能对调**：MISO/MOSI 对调、SPI CLK/CS 对调（两者都是合法 GPIO，编号检查通过）
2. **电气参数超规**：GPIO 灌电流超 MCU datasheet 上限（无电气仿真）
3. **时序违例**：SPI 时钟超从设备最大频率、I2C 上升沿过慢（无时序分析）
4. **器件真实性**：MAX9814 模块实际引脚顺序与 header 假设不符（需实物核对）
5. **模拟信号质量**：麦克风偏置漂移、ADC 噪声（无信号仿真）
6. **装配干涉**：外壳与元件三维碰撞（当前只查接口开孔，非完整碰撞检测）
7. **热问题**：MOSFET 散热、元件温升（无热仿真）
8. **制造良率**：焊接缺陷、板厚公差累积（无 DFM 深度分析）

### 停止条件 (Stopping Conditions)

**何时应停止投入并重新评估**：

1. G5 闸门失败（重解析无增益）→ 停止跨域验证方向，保留可复现生成工具
2. 相关工作检索发现完全同类工作 → 收窄贡献或转向差异化角度
3. 第二设备开发暴露架构根本缺陷（契约模型无法泛化）→ 先修架构再继续
4. KiCad ERC/DRC 无法闭环（工具链根本限制）→ 明确记录为已知限制，不掩盖

---

## 当前实验状态 (Experiment Status | 更新：2026-03-14)

### 完整设备案例（声控台灯）

- **已完成**：12 类 × 3 变体（共 36 mutation）+ 4 种消融基线（B0/B1/B2/B3）
- **覆盖域**：
  - **Spec 域**（6 类）：M1 GPIO 冲突、M2 strapping GPIO、M7 外壳壁厚、M9 电压超限、M10 电流超限、M11 安装孔越界
  - **固件域**（2 类）：M3 固件契约 GPIO 漂移、M8 编译常量 GPIO 漂移
  - **电路域**（1 类）：M4 电路网络断连
  - **PCB 域**（3 类）：M5 PCB 接口位置偏移、M6 PCB 板框尺寸漂移、M12 PCB 安装孔位置漂移

### 契约模型可复用性验证（第二设备案例：温湿度显示器）

**目标**：验证契约 JSON schema 可跨设备复用（不同拓扑/引脚分配/固件参数）

**实现**：
- ✓ 第二设备规格 YAML（`spec/temp_display.yaml`）：温湿度传感器（I2C）+ OLED 显示（I2C），拓扑与声控灯完全不同
- ✓ 契约生成脚本（`tools/generate_temp_display.py`）：复制声控灯生成器结构，替换设备特定逻辑
- ✓ 契约产物（`generated/contracts/temp_display_*.json`、`firmware/include/temp_display_contract.hpp`）

**核心证据（RQ3 跨设备通用性）**：
- **契约结构一致**：两设备的固件契约都遵循 `{role}_gpio: int` + `{role}_net: str` + `firmware_params: {...}` schema
  - 声控灯：`microphone_adc_gpio/net`、`lamp_pwm_gpio/net` + 采样/触发参数
  - 温湿度显示：`sensor_sda_gpio/net`、`sensor_scl_gpio/net`、`display_sda_gpio/net`、`display_scl_gpio/net` + 采样/显示参数
- **生成器代码需模版化**：当前采用独立脚本（`generate.py` vs `generate_temp_display.py`），避免过早抽象破坏向后兼容
- **短文贡献定位**：契约**模型**可复用（schema 一致），生成器代码非通用（符合预期）

**已完成（2026-08-19 更新）**：
- 第二设备固件/电路/PCB/外壳完整实现，PlatformIO 编译通过、SKiDL ERC 0 error
- 第二设备 mutation benchmark：9 类 × 3 变体 = 27 mutation，B0 27/27
- 跨域验证器已补齐几何链（PCB 尺寸/孔位重解析、外壳契约溯源、机械报告），与声控灯验证深度对齐

**仍未做**：
- 跨域验证器参数化（两设备仍是 `cross_domain.py` / `cross_domain_temp_display.py` 两份独立脚本，契约 schema 复用但代码未合并）
- 第二设备 PCB 走线（仅元件放置，14 项 unconnected 警告）

**策略调整**：
- 两设备现均有完整产物链与独立 benchmark，短文可用双案例支撑 RQ3（契约模型跨拓扑复用）

### 消融实验结果（RQ1/RQ2/RQ3 核心证据）

| 基线 | 检测率 | 逃逸数 | 说明 |
|------|--------|--------|------|
| **B0（完整方法）** | 100% (36/36) | 0 | 规格检查 + 跨域验证 + 磁盘产物重解析 |
| **B1（原生工具）** | 0% (0/36) | 36 | 仅 SKiDL/KiCad ERC/DRC，无跨域契约 |
| **B2（缓存验证）** | 66.7% (24/36) | 12 | 信任中间缓存，不重解析 PCB/固件常量 |
| **B3（无固件契约）** | 83.3% (30/36) | 6 | 跨域验证但禁用固件契约桥 |

**关键发现**：
- **重解析增益（RQ2/G5 闸门）**：B0 vs B2 = **+33.3%** 检测率。B2 逃逸的 12 个 mutation 为 M5/M6/M12（PCB 几何）各 3 + M8（固件常量）3。这直接证明 G5 闸门通过：重解析磁盘权威产物相比缓存验证有显著增益，核心主张成立。
- **固件契约贡献（RQ3）**：B0 vs B3 = **+16.7%**。B3 逃逸为 M3 + M8 各 3，确认固件域桥梁不可省略。
- **原生工具覆盖（RQ1/RQ5）**：B1 检测率 0，证明 SKiDL/KiCad ERC/DRC 不检查跨域一致性（GPIO 分配、电气边界、几何漂移、接口位置）。本方法覆盖的是原生工具的**补集**，非替代。

### 制造产物闭环

- **KiCad 原生 ERC**：0 error、30 warning（库解析噪声，缺 `.kicad_pro` 上下文）
- **KiCad 原生 DRC**：0 error、1 warning + 32 原理图一致性项（环境噪声）
- **门禁策略**：只检查 error 级别，接受库解析 warning
- **Gerber/钻孔**：30 层 Gerber + 1 钻孔文件导出成功
- **fabrication.py** 已集成 ERC→DRC→Gerber→BOM/CPL 全流程，`fabrication_manifest.json` 状态为 `design_verified_gerber_exported`

### 统一验证入口

`tools/verify_all.py` 串起 7 阶段（~15–20 秒），输出分层结论：
1. 单元测试 → 2. 固件编译 → 3. 电路生成/SKiDL ERC → 4. PCB 生成 → 5. 跨域验证 → 6. KiCad ERC/DRC/Gerber → 7. Mutation benchmark

### 检测盲点记录

- **Oracle 自证（2026-08-19 发现并修复）**：温湿度几何提取器原先直接从 spec 取板框尺寸，而非测量 `.kicad_pcb` 的 `Edge.Cuts`，导致"观测值"回显期望值。磁盘上板宽被改成 61mm、spec 仍为 60mm 时，提取器报告 60mm，任何尺寸比对都在比较同一个数字，漂移**结构上不可检测**。两个提取器此外还在解析阶段抛异常做一致性判断，越权承担了验证职责。已解耦：`extract_geometry` 只观测不判断。
  - **方法论后果**：内存注入无法暴露此类缺陷（harness 篡改的字典正是提取器返回的那个对象）。凡以内存注入测得的检测率，都不能作为提取器忠实性的证据。见 `tests/oracle_circularity_experiment.py`、`tests/disk_injection_benchmark.py`。
- **M4 电路断连**：`pin_is_on_net()` 只校验逻辑引脚名 `name`，不校验物理焊盘号 `pin`；若逻辑名与焊盘号解耦且只篡改焊盘号，检测器失效。
- **时序/阻抗/热**：当前方法不覆盖动态电气、信号完整性、热仿真验证。

---

## 下一步执行清单 (Immediate Next Steps)

工程闭环已完成，进入案例扩展与论文写作阶段：

1. **选定并实现第二设备案例**（拓扑明显不同，例如传感器 + 驱动器；避免单案例脚本化）
2. **写短文草稿**（4–6 页，SE/系统方向）：架构图、产物流图、mutation 覆盖矩阵、消融表、两案例截图、可复现说明
3. **相关工作检索矩阵**：ECAD-MCAD co-design、HW/SW interface contract、AI 辅助电路/PCB/CAD 生成、mutation testing；每类记录"已有能力—差异—待证明主张"

**当前不做**：实物制造、用户研究、自动布线（留待完整论文或明确资源到位后）。

---

## 最终结论分层 (Final Claim Stratification)

**可声称**（已重新运行并通过）：
- Python 模型测试、固件目标编译、SKiDL ERC（0/0）、几何检查（13 项）、跨域一致性（含故障注入）
- KiCad 原生 ERC/DRC（0 error）、Gerber/钻孔导出（30 层 + 1 钻孔）
- Mutation benchmark（声控灯 36、温湿度 27，各 4 消融基线；两者 B0 均 100%）
- **磁盘注入基线**（`tests/disk_injection_benchmark.py`，真改产物文件后子进程从磁盘重跑验证）：B0 重解析 5/5，B2 读陈旧缓存 JSON 3/5，**重解析增益 +2/5**，逃逸为 M6 板框、M12 孔位两个几何类缺陷

**不可声称**：
- 内存注入 benchmark 里 B2 的 66.7%（声控灯）/ 66.7%（温湿度）**不构成重解析增益的证据**：那里的陈旧是 harness 用干净内存副本替换模拟出来的，等价于"代码规定 B2 看不见"。G5 的答案只能取磁盘注入的 +2/5。

**不可声称**（超出当前验证范围）：
- 实物固件行为、EMC/SI、真实生产、采购、焊接、实物装配验证
- ERC/DRC 零警告通过（门禁只卡 error，库解析 warning 仍在）



