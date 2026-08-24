# vibe-device 项目现状与路线图
**2026-08-24 调研结果与方向确认**

---

## 一、项目定位

**工程目标**（主线）：生成式多产物嵌入式硬件设计系统
- 从单一 YAML 规约生成：固件（ESP32-C3 C++）、电路（SKiDL → KiCad netlist）、PCB 布局（.kicad_pcb）、3D 打印外壳（STL/STEP）
- 跨域一致性验证：从磁盘重解析产物，检查 spec ↔ firmware ↔ circuit ↔ PCB ↔ mechanical 的端到端对齐
- Mutation testing 守护检出率：当前 36/36（声控灯）和 27/27（温湿度显示）

**科研主张**（副线，服务于主线）：如果发论文，需要可辩护的窄口
- 不是"LLM + 约束求解"（那是 IEEE ICLAD 会议的 CFP，不是贡献）
- 不是"三产物生成"（Echidna SCF 2019 已做）
- 可能的位置：可判定静态溯源谓词 + 磁盘注入 harness

**优先级明确**：工程价值不依赖文献空白。做出来、能用、有数据守护 > 找到窄口发顶会。

---

## 二、已完成工作（5 次 commit，今天）

### 合并四个共享模块（从 N=2 推导）

| 模块 | 原相同率 | 新文件 | commit |
|---|---|---|---|
| 几何提取 | ~100% | `tools/geometry.py` | 82f2895 |
| 跨域验证 | 72.8% | `tools/validate.py` | fe35f20 |
| 外壳生成 | 77.6% | `mechanical/enclosure.py` | 9dcd5cd |
| 契约生成 | 70.8% | `tools/contracts.py` | 827ebfa |

净变化 +960/-1650 行。旧模块全部保留为签名兼容的转发层，17 处调用点未改动。

**检出率全程保持**：声控灯 B0=36/36 B1=0/36 B2=24/36 B3=30/36；温湿度 B0=27/27 B1=0/27 B2=18/27 B3=21/27。

### 设备描述符（`tools/devices.py`）

承载全部设备差异，声控灯 48 行 / 温湿度 61 行：
- 路径（10-13 行，可从命名约定派生）
- `Role`：角色键名映射（因两设备命名规则不一致，必须显式）
- `BusMember`：总线拓扑断言（温湿度 6 条，声控灯 0 条）
- `SideCut` / `TopOpening` / `VentArray`：机械特征
- `spec_validators`：设备特有物理约束（callable，非字符串）

### Oracle 锚定发现与修复

**实例 1（已修复）**：温湿度几何提取器读 spec 的 `pcb.size_mm` 而非测量 `Edge.Cuts`。磁盘 61mm、spec 60mm 时报告 60mm——观测值是期望值的回声，比较两边是同一个数，**漂移结构上不可检测**。

修复：`extract_geometry(board_path, device)` 签名里没有 spec 参数，缺陷从"已修复"变成"不可表示"。

**测量**（`tests/disk_injection_benchmark.py`，B4 干预配置）：

| 配置 | 检出 |
|---|---|
| B0 忠实观测 | 5/5 |
| B2 读陈旧缓存 JSON | 3/5 |
| B4 提取器重锚定到 spec | 4/5 |

重锚定代价 = 1/5（M6 板框漂移逃脱；M12 孔位仍被抓到，因为只有尺寸被锚定）。

**实例 2（已标注，无害）**：`mechanical/enclosure.py` 的 `window_within_outer` 两边同源。`tests/anchoring_probe.py` 实测：板框缩放 ±50%、开孔跟着动，6 项扰动中 3 项通过（不该通过）。它能抓相对错位，抓不到板框本身错——后者由 `validate.py` 拿 contract 比 spec 负责。

**方法学要点**：内存注入 harness 结构上看不见这类缺陷，因为它篡改的是提取器已经返回的字典，位于缺陷下游。只有改磁盘产物文件、子进程从磁盘重跑验证才能暴露。

### 已还的技术债

`spec_validators` 曾是字符串 + 注册表查找（inner-platform effect）。已改回直接传 callable（commit e2399f6）。`additive_features` 保留字符串，但因 `microphone_holder` 需要 build123d 几何原语，放进 `devices.py` 会造成循环导入——这是真实约束，已注明。

---

## 三、现有研究汇总（2026-08 两轮查重结果）

### 3.1 直接竞品：生成式硬件设计

| 工作 | 年份/场地 | 覆盖 | 对我们的威胁 |
|---|---|---|---|
| **Echidna** (Merrill, Garza, Swanson) | SCF 2019, DOI 10.1145/3328939.3329004 | **固件 + 电路 + 3D 打印几何**，决策树搜索设计空间，"plug and fabricate" 文件 | **最严重**。三产物生成七年前就做了，且在 SCF（目标社区之一）。摘要未提 validation/verification/oracle，但这是摘要级推断，**必须读全文** |
| **pcbGPT** | arXiv:2606.01188, cs.HC | 自然语言 → KiCad 原理图，Python DSL，生成-执行-修复循环，20 个嵌入式任务 pass@1=0.90 | 落在目标社区，例子是 MCU+IMU+I2C 可穿戴节点。**不覆盖固件和外壳**（全文 grep 确认缺失）——这是它留的唯一缝 |
| **PCBSchemaGen** | arXiv:2602.00510v2 | 数据手册诱导 schema + 5 层确定性验证器 + Thompson Sampling 修复循环，227 任务，81.3% | 把"LLM + 检查器 + 修复循环"泛化成 stated recipe。**它的 baseline 表就是 Self-Refine / Reflexion，然后打败它们** |
| **CircuitLM** | arXiv:2601.04505, **ICLAD 2026 已接收** | 五阶段多 agent，确定性 ERC + LLM-as-judge 双层评估 | 唯一有真实场地的同类工作 |
| **HWE-Bench** | arXiv:2603.18102, cs.AR | 300 板级任务 + 2914 数据手册，静态 ERC 后接仿真 | 定死了难度基线（最好模型 8.15%）和评估范式 |
| **AnalogCoder / -Pro** | arXiv:2405.14918, 2508.02518 | 模拟电路，多模态诊断-修复反馈循环 | 建立 propose/check/diagnose/repair 于 2024 中 |
| **RefEvo** | arXiv:2604.24218 | SoC SystemC 参考模型，双生成器 + Dialectical Arbiter | 命名了 "Coupled Validation Failure"，但机制是**采样导致的相关幻觉**（原文 "shared hallucinations"），且**无静态分析/溯源/可判定性/数据流**（全文关键词验证） |

**结构性事实**：IEEE **ICLAD**（LLM-Aided Design）已办到第二届。一个组合有自己的 CFP 时，它是领域而非贡献。

### 3.2 工具生态（无学术出版）

| 工具 | 覆盖域 | 状态 |
|---|---|---|
| **atopile** | 电气单域，真符号约束求解器（`src/faebryk/core/solver/`），单位/容差/断言，约束选料 | v0.16，3.6k star，dblp 0 命中 |
| **tscircuit** | **电气 + 机械**，`@tscircuit/create-fdm-enclosure`（元件拥有开孔，几何派生） | 2026-07-21 首发，已进主包依赖 |
| **boardsmith** | **电气 + 固件**，HIR 类型化中间表示，9 阶段 + 11 项约束检查，ERCAgent 有界修复 | 2026-03，28 star，AGPL |
| **JITX** | 电气，AI 改代码 + HFSS 仿真闭环 | 商业，客户含 Lockheed/OpenAI |
| **Polymorphic Blocks** | 电气，类型化层级块 + generators | UIST'20/'21, SCF'22, CHI'24 |

### 3.3 方法学先例

| 主题 | 关键工作 | 状态 |
|---|---|---|
| Oracle 锚定 | **Canedo**, arXiv:2608.17214 (2026-08-17) | 命名 oracle anchoring、specification-anchored vs state-anchored、reaching predicate 在 import-and-call 图上可判定、空管模拟器实测。**对象是手写 oracle，不提 LLM 不提克隆** |
| 溯源即性质 | **Source-of-Authority SLR**, arXiv:2607.05031 | 83 篇综述，明确框成"判决权威从哪来"，统计过半 LLM-oracle 无规约下判决 |
| 退化机制 | **Self-Repair Trap**, arXiv:2608.05917 | 迭代修复把 oracle 推向"更易满足但更不能检出缺陷" |
| 行为测量 | **Building to the Test**, arXiv:2606.28430 | 生产 agent + 222 测试，实测 agent 对着检查造而非对着需求造 |
| Testbench 变异审计 | **GateTruth**, arXiv:2608.12635 | "永不失败的 testbench 不是证据"。注入对象是**设计**，非提取器下游产物文件 |
| Vacuity | Beer et al. CAV'97/FMSD'01；Kupferman & Vardi STTT'03 | 检查通过但不可能失败 |
| Certifying algorithms | McConnell et al., Comp. Sci. Review 2011 | witness predicate 的 **simplicity** 要求已排除 spec 回显退化例 |
| 故障代表性 | Natella et al. TSE 2013；Just et al. FSE 2014 | 注入层次决定评估能检出什么 |
| 生成器/验证器独立 | IEEE 1012 IV&V；Knight & Leveson TSE 1986 | 已是标准原则 |
| 一般架构 | LLM-Modulo (ICML'24)；CEGIS (ASPLOS'06)；OGIS (Acta Inf.'17) | "LLM 提议 + 外部验证"二十年前的框架 |
| 跨域约束 | MDO；monotone co-design (Censi)；Mehta ASME JMR 2015 / IROS 2014 | 耦合域约束 + 机电软三产物协同生成 |
| ECAD-MCAD | Wilcox BYU MS thesis 2008；SysML v2（ShapeItems/CSG/RCC-8 干涉检查） | SysML v2 止于概念包络，无 PCB 语义，不生成固件 |

### 3.4 查重裁决（四维度全部 occupied）

| 主张 | 裁决 |
|---|---|
| LLM + 约束求解作为架构 | ❌ 只能当 setting 段 |
| LLM 生成的约束系统性锚定 + 测量 | ❌ 现有框法不行（RefEvo + SLR + Self-Repair Trap 已占）<br>✅ **窄口**：可判定静态溯源谓词 |
| 跨域（固件+PCB+机械）约束求解 | ❌ MDO / Mehta / Echidna 已占。**另注：我们没有 solver，只有 checker，别叫 solver** |
| 生成器/验证器独立性作为原则 | ❌ IEEE 1012 / Knight & Leveson / PCBSchemaGen 已写 |
| **磁盘注入 vs 内存注入** | ✅ **唯一干净的方法学主张** |
| 手写 vs 生成的锚定率对比 | ✅ 仍空 |

### 3.5 术语纪律（一个新词都别造）

- cross-domain **consistency checking**（不是 solving）
- **source of authority** / oracle provenance
- **testbench qualification**（我们的检出率方法）
- **specification-anchored** vs **state-anchored**
- **Coupled Validation Failure**（RefEvo 的词，用时须区分机制）
- **mixed-domain computational implementation**（Echidna 的词）

---

## 四、工程计划（主线，优先级从高到低）

### 4.1 立刻做：生成器原型（验证从规约到电路的可行性）

**目标**：确认"从 spec.yaml 生成电路网表"这条路是否可走。

**步骤**：

1. **逆向生成**（1-2 小时）
   - 读 `hardware/skidl/temp_display.py`（手写版），提取拓扑模式："ESP32 + I2C 总线 + 2 个 I2C 设备 + 上拉"
   - 写 50 行 I2C 总线生成器原型：
     ```python
     def generate_i2c_bus(controller_pins, devices, pullup_kohm=4.7):
         sda_net = Net("I2C_SDA"); scl_net = Net("I2C_SCL")
         sda_net += controller[controller_pins['sda']]
         scl_net += controller[controller_pins['scl']]
         for dev in devices:
             sda_net += dev["SDA"]; scl_net += dev["SCL"]
         # 上拉到 VCC
         ...
     ```
   - 用它重新生成 temp_display 的网表，跟手写版 `diff`
   
2. **判断匹配度**
   - 匹配 >90%：说明规则提取对了，继续扩展
   - 匹配 <70%：说明缺关键约束（去耦、走线规则等），评估补全成本
   - 如果成本过高：**转 4.2 方案（用 atopile 当后端）**

**交付物**：`tools/circuit_gen.py`（原型，≤100 行），加一份 匹配度报告（generated vs hand-written 的 diff）。

### 4.2 如果生成器卡住：atopile 集成方案

**架构**：

```
用户写 spec.yaml（简化版）
    ↓
我们的工具转换成 atopile .ato DSL
    ↓
atopile 生成 KiCad schematic + BOM（它有约束求解器）
    ↓
我们的 geometry extractor 读 .kicad_pcb
    ↓
我们的 validate.py 检查跨域一致性
    ↓
我们的 mutation benchmark 守护检出率
```

**优势**：
- 我们做的是 atopile **缺**的：跨域一致性验证 + mutation testing
- 不重新发明电路求解器
- 工程快速出成果

**风险**：
- atopile v0.16 布局生成还不成熟
- 要学它的 DSL，写转换器
- 如果 atopile API 大改，我们跟着变

**决策点**：生成器原型结果出来后，匹配度 <70% 就走这条。

### 4.3 第三个设备（测试泛化能力）

**候选**：ESP32-C3 + BMP280（气压传感器，I2C）+ WS2812（灯带，GPIO PWM）

**为什么这个组合**：
- I2C 部分复用 temp_display 的生成规则
- GPIO PWM 输出复用 voice_lamp 的输出链规则
- **混合拓扑**：既有总线（I2C）又有点对点（GPIO），测试生成器能不能组合规则

**通过标准**：
- 生成的电路/布局能打板
- 固件能跑（气压读数显示到灯带颜色）
- 跨域验证通过
- Mutation benchmark 守住 ≥24/27 的检出率（参考温湿度的 B2 基线）

**时间估算**：
- 如果生成器原型可行：1-2 天（规约写完，生成器填空，测试）
- 如果走 atopile 集成：3-5 天（学 DSL、写转换器、调试）
- 如果全手写：2-3 天（参考前两个设备的工作量）

### 4.4 长期架构选择

| 方案 | 电路生成 | 优势 | 劣势 |
|---|---|---|---|
| A. 自研生成器 + 组件库 | 我们写 | 可控、可定制 | 重新发明轮子，月为单位工作量 |
| B. atopile 后端 | atopile | 快、有求解器 | 外部依赖、DSL 学习曲线 |
| C. 手写 + 共享模板 | 每设备手写 | 简单直接 | 不 scale，N 大时重复劳动 |

**现阶段建议**：先试 A（原型验证），不行就 B，C 是 fallback。

---

## 五、科研计划（副线，服务于工程）

### 5.1 必做：读 Echidna 全文

**目标**：确认它到底有没有做产物核验。摘要说"complete and valid design"，但 valid 是搜索约束还是事后检查？

**方法**：
- 作者主页 PDF 被网络策略挡（curl http=000）
- 可能的路径：
  1. Devon Merrill 的博士论文（UCSD，搜 ProQuest）
  2. 引用 Echidna 的后续工作（比如 Chattoraj/Lin/Mehta CASE 2024）的转述
  3. 联系作者要 PDF
  4. UCSD 校内镜像（如果有访问权限）

**决策依据**：
- 如果 Echidna **有**事后核验：我们的产物级差异点消失，必须改主张
- 如果 Echidna **没有**核验：我们的"生成 + 验证"组合仍有空间

### 5.2 等待触发：静态溯源谓词形式化

**什么时候做**：当我们遇到第二个锚定实例时。

第一个是 Edge.Cuts 提取器（已修复），第二个可能出现在：
- 如果用 LLM 生成电路检查逻辑（比如"生成一个检查 I2C 上拉电阻存在的规则"），而它把 spec 里的期望值抄进检查
- 如果用 LLM 生成机械约束（比如"生成一个检查开孔在板框内的规则"），而它把板框尺寸同时用作被检查对象和边界

**如果没遇到**：就别强行做。两个手写实例不足以支撑"LLM 生成约束系统性锚定"的主张（那个位置被 RefEvo + SLR + Self-Repair Trap 占了）。

**如果遇到了**：
1. 形式化定义：`anchored(check, spec) ⟺ ∃ reaching path from spec to check's expected value`
2. 在 import-and-call 图上实现判定算法（Canedo 说可判定）
3. 对比手写 vs LLM 生成的锚定率（这个位置仍空）

### 5.3 论文写作（如果要发）

**不发也可以**。工程系统本身有价值，开源出来让人用，或者攒到五个设备再发。

**如果要发，定位是**：

- **标题/摘要**：不提"LLM + 约束求解"（baseline），主张"端到端生成 + 跨域验证 + 实测检出率"
- **Section 2 开头就说**：我们不是第一个生成三产物的（cite Echidna），不是第一个发现 validation failure 的（cite RefEvo），我们的贡献是：
  1. 端到端系统（固件可烧、PCB 可打板、外壳可打印）
  2. 跨域一致性验证（磁盘重解析 + 实测 36/36 和 27/27）
  3. **磁盘注入 harness**（暴露内存注入的结构盲区，1/5 代价实测）
- **锚定当 case study 写**：Edge.Cuts + 机械边界同源，不当主线
- **预答审稿意见**：
  - "这不就是 RefEvo 的 coupled validation 吗？" → "RefEvo 是采样幻觉，我们是确定性数据流；他们用多 agent 互纠，我们用静态谓词 + 磁盘注入"
  - "pcbGPT 也做 MCU+I2C" → "pcbGPT 不生成固件和外壳（全文 grep 确认），且 pass@1=0.90 基于构造任务；我们的 mutation benchmark 是真实缺陷注入"

**必引文献**（优先级）：

1. Canedo 2608.17214（我们的基础）
2. GateTruth 2608.12635（约束我们的 mutation 框法）
3. RefEvo 2604.24218（现象最近邻，**必读全文**）
4. Source-of-Authority SLR 2607.05031（溯源已被框定）
5. Echidna SCF 2019（三产物先例，**必读全文**）
6. pcbGPT / PCBSchemaGen / CircuitLM（同领域竞品）
7. Self-Repair Trap 2608.05917、Building to the Test 2606.28430（退化机制）

**目标场地**（按匹配度排序）：
- IEEE ICLAD 2027（最匹配，但风险是整个社区都在做 LLM+硬件）
- ACM SCF（Echidna 的场地，侧重 fabrication）
- CHI / UIST（如果强调 HCI 角度："非电气工程师也能做嵌入式设备"）
- Tool paper track：ICSE/FSE/ASE（如果主打工程系统）

---

## 六、决策树（下一步怎么走）

```
现在 → 写 I2C 生成器原型（1-2 小时）
         ↓
      匹配度 >90%？
         ├─ 是 → 扩展到第三设备（BMP280 + WS2812）
         │       ↓
         │    泛化成功？
         │       ├─ 是 → 继续自研生成器路线
         │       │       ├─ 添加 SPI / UART / ADC 规则
         │       │       ├─ 设计第四、第五设备
         │       │       └─ 考虑布局生成器（优化算法，难）
         │       └─ 否 → 转 atopile 集成方案
         │
         └─ 否 → 评估补全成本
                 ├─ 可接受（<2 周） → 继续自研
                 └─ 不可接受 → 转 atopile 集成方案

（并行）Echidna 全文 → 确认产物级差异点
            ↓
         有核验？
            ├─ 是 → 我们的空间变窄，重新框主张
            └─ 否 → "生成 + 验证"组合仍有价值

（触发式）遇到第二个锚定实例？
            ├─ 是 → 形式化溯源谓词 + 手写 vs 生成对比
            └─ 否 → 不强行做
```

---

## 七、风险与缓解

| 风险 | 概率 | 影响 | 缓解 |
|---|---|---|---|
| 生成器原型匹配度低（<70%） | 中 | 自研路线受阻 | 立刻转 atopile 集成方案 |
| Echidna 全文证明它做了产物核验 | 中 | 产物级差异点消失 | 改主张为"实测检出率 + 磁盘注入方法" |
| 第三设备 mutation benchmark 检出率<20/27 | 低 | 泛化能力不足 | 分析失败模式，补充 validator 规则 |
| atopile 布局生成不成熟 | 高 | 集成方案受限 | 布局仍手写，只用 atopile 做电路 |
| 找不到足够窄的科研口发顶会 | 高 | 论文被拒 | 接受"发工程型场地"或"不发论文，开源" |
| N=2 抽象在 N=3 时崩溃 | 中 | 描述符重构 | 预期风险，第三设备是测试，失败就重构 |

---

## 八、资源与时间估算

### 已投入（今天）
- 四次合并 + 查重 workflow：~4 小时实际编码 + ~3 小时 agent 后台运行
- 净产出：+960/-1650 行，5 次 commit

### 近期计划（接下来 1-2 周）
- I2C 生成器原型：1-2 小时
- 判断路线 + 第三设备：1-3 天（取决于走哪条路）
- Echidna 全文阅读：0.5-1 天（取决于获取难度）

### 中期（1-3 个月，如果继续）
- 自研生成器路线：月为单位（组件库 + 拓扑规则 + 布局）
- atopile 集成路线：周为单位（DSL 学习 + 转换器 + 调试）
- 论文撰写（如果要发）：2-4 周

### 天花板决策
**什么时候停**：
1. 如果第三设备后发现泛化成本 > 预期收益，停在三个设备，转为案例研究或工具论文
2. 如果 Echidna 全文 + RefEvo 详读后发现科研空间彻底关闭，接受"工程系统"定位
3. 如果用户不想继续投入研究时间，随时可以停——已有的两个设备 + 检出率数据已经是完整交付物

---

## 九、现在做什么

**立刻开始**：`tools/circuit_gen.py` 原型，目标 1-2 小时内出结果。

**如果你想先看 Echidna 全文再决定**：那就暂停生成器，派个任务去弄全文（我可以写个 workflow 试各种路径）。

**如果你觉得太复杂想简化**：那就把科研部分全删掉，只做工程——三个设备做出来、能用、有数据，这本身就是交付物。

你倾向哪个？
