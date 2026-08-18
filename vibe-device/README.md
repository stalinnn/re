# Vibe Device - Voice-Controlled Lamp

声控台灯嵌入式闭环验证项目，展示从产品意图到固件/PCB/外壳的生成式设计流程及跨域一致性验证方法。

## 项目目标

- **不涉及商业制造**：聚焦设计产物生成与验证，不实际下单或制造硬件
- **MVP 功能**：声音超过阈值切换 LED 状态（不做语音识别）
- **低压安全**：USB-C 5V 供电，首版限定 300mA LED 负载
- **控制器**：Seeed Studio XIAO ESP32-C3
- **麦克风**：MAX9814（约 2Vpp、偏置约 1.25V）
- **核心验收**：固件 GPIO、PCB 接口、外壳开孔机械参数跨域一致；篡改后必须检测失败

## 架构

三个信息域（固件、PCB、3D）通过显式契约连接：

- **规格** (`spec/voice_lamp.yaml`)：产品意图、边界、引脚分配、网络名称、板框尺寸、公差、制造限制
- **固件** (`firmware/`)：Arduino 风格状态机 + 硬件适配层，编译为契约头文件
- **硬件** (`hardware/`)：SKiDL 原理图 → KiCad 原理图/PCB、PCB 几何提取 → 外壳契约
- **机械** (`mechanical/`)：Build123d 参数化外壳，只读 PCB 几何契约

**关键设计决策**：

- `spec/voice_lamp.yaml` 存意图/边界，不存器件布局坐标
- `hardware/voice_lamp_pcb.py` 是确定性 PCB 布局源
- `tools/pcb_geometry.py` 独立重读磁盘 `.kicad_pcb` 提取几何
- `generated/contracts/enclosure.json` 来源于真实 PCB 文件
- `tools/cross_domain.py` 重新解析磁盘 PCB 并核对规格/固件常量/原理图网络/PCB/外壳契约，不盲信旧 JSON

## 验证边界

### ✓ 可声称（已验证）

- **模型测试**：灯控状态机单元测试通过
- **目标编译**：固件成功编译为 ESP32-C3 目标（RAM 4.2%、Flash 18.9%）
- **SKiDL ERC**：0 error、0 warning
- **几何检查**：PCB 提取自 `.kicad_pcb` 通过 13 项机械验证
- **跨域一致性**：规格 ↔ 固件契约 ↔ 固件常量 ↔ 电路网络 ↔ PCB 几何 ↔ 外壳契约 ↔ 机械验证
- **KiCad 原生 ERC/DRC**：0 error（30 个 ERC 警告、1 个 DRC 警告 + 32 个原理图一致性项为环境噪声，不阻塞）
- **Gerber/钻孔导出**：30 层 Gerber + 1 个钻孔文件成功导出
- **Mutation benchmark**：36 个 mutation（12 类 × 3 变体）+ 4 种消融基线（B0 完整方法 100% 检测、B1 原生工具 0%、B2 缓存验证 66.7%、B3 无固件契约 83.3%）

### ✗ 不可声称（未验证或超出范围）

- **实物固件行为**：无实际器件测试
- **EMC/SI 合规性**：未验证电磁兼容或信号完整性
- **真实制造**：未采购、焊接或装配实物
- **零警告**：KiCad 库解析警告仍存在（门禁只检查 error 级别）

## 快速开始

### 环境要求

- Python 3.11+、PlatformIO CLI、KiCad 10.0+
- 依赖：`pip install -r requirements.txt`（platformio、build123d、PyYAML、skidl==2.3.0、kiutils==1.4.8）

### 统一验证入口

```powershell
$env:PYTHONUTF8='1'; python tools/verify_all.py
```

这会串起以下流程（约 20 秒）：

1. **单元测试**（模型、规格、跨域）
2. **固件编译** — PlatformIO 目标构建
3. **电路生成** — SKiDL ERC → KiCad 原理图/网表
4. **PCB 生成** — 确定性布局 → `.kicad_pcb`
5. **跨域验证** — 重解析磁盘产物并检查一致性
6. **制造清单** — KiCad ERC/DRC → Gerber/钻孔 → BOM/CPL
7. **Mutation benchmark** — 36 个 mutation，4 种消融对比

验证报告写入 `verification_report.json`，分层结论直接输出到终端。

### 单独运行组件

```powershell
# 固件编译
pio run -e seeed_xiao_esp32c3

# 电路 + 原理图
python hardware/voice_lamp_circuit.py

# PCB 布局
python hardware/voice_lamp_pcb.py

# 外壳生成
python mechanical/voice_lamp_enclosure.py

# 跨域验证
python tools/cross_domain.py

# 制造清单（含 KiCad ERC/DRC/Gerber）
python tools/fabrication.py

# Mutation benchmark
python tests/mutation_benchmark.py
```

## 目录结构

```
vibe-device/
├── spec/
│   └── voice_lamp.yaml          # 产品规格（唯一真相源）
├── firmware/
│   ├── include/
│   │   ├── lamp_control.hpp     # 状态机声明
│   │   └── device_contract.hpp  # 固件契约（生成）
│   └── src/
│       └── main.cpp             # Arduino 主程序
├── hardware/
│   ├── voice_lamp_circuit.py    # SKiDL 原理图生成器
│   ├── voice_lamp_pcb.py        # 确定性 PCB 布局生成器
│   ├── libraries/               # 自定义封装库
│   ├── kicad/                   # KiCad 项目文件
│   │   ├── voice_lamp.kicad_sch
│   │   └── voice_lamp.kicad_pcb
│   └── generated/
│       ├── circuit.json         # 电路清单
│       ├── skidl_erc.json       # SKiDL ERC 报告
│       ├── pcb_geometry.json    # PCB 几何提取
│       └── fab/
│           ├── kicad-erc.json   # KiCad ERC 报告
│           ├── kicad-drc.json   # KiCad DRC 报告
│           ├── voice_lamp_bom.csv
│           ├── voice_lamp_cpl.csv
│           ├── fabrication_manifest.json
│           └── gerbers/         # Gerber + 钻孔文件
├── mechanical/
│   ├── voice_lamp_enclosure.py  # Build123d 参数化外壳
│   └── generated/
│       ├── mechanical_validation.json
│       ├── voice_lamp_base.{stl,step}
│       └── voice_lamp_lid.{stl,step}
├── generated/contracts/         # 跨域契约
│   ├── firmware.json
│   ├── pcb.json
│   └── enclosure.json
├── tools/
│   ├── generate.py              # 规格验证 + 契约生成
│   ├── cross_domain.py          # 跨域一致性验证
│   ├── pcb_geometry.py          # PCB 几何提取
│   ├── fabrication.py           # KiCad 检查 + 制造清单
│   └── verify_all.py            # 统一验证入口
├── tests/
│   ├── test_voice_lamp.py       # 单元测试（9 项）
│   └── mutation_benchmark.py    # Mutation testing（36 项）
├── paper/
│   └── vibe_device_research_blueprint.md  # 研究蓝图 v1.0
├── platformio.ini
├── requirements.txt
└── verification_report.json     # 最新验证报告
```

## 输出产物

- **固件**：`.pio/build/seeed_xiao_esp32c3/firmware.{elf,bin}`
- **原理图**：`hardware/kicad/voice_lamp.kicad_sch`
- **PCB**：`hardware/kicad/voice_lamp.kicad_pcb`
- **Gerber/钻孔**：`hardware/generated/fab/gerbers/`（30 层 + 1 钻孔）
- **BOM/CPL**：`hardware/generated/fab/voice_lamp_{bom,cpl}.csv`（9 器件、5 机器贴装）
- **外壳 STL/STEP**：`mechanical/generated/voice_lamp_{base,lid}.{stl,step}`
- **契约**：`generated/contracts/{firmware,pcb,enclosure}.json`
- **验证报告**：`verification_report.json`、各阶段 ERC/DRC/几何 JSON

## Mutation Benchmark 结果

| 基线 | 检测率 | 逃逸 | 说明 |
|------|--------|------|------|
| **B0（完整方法）** | 36/36 (100%) | 0 | 规格检查 + 跨域验证 + 磁盘产物重解析 |
| **B1（原生工具）** | 0/36 (0%) | 36 | 仅 SKiDL/KiCad ERC/DRC，无跨域契约 |
| **B2（缓存验证）** | 24/36 (66.7%) | 12 | 信任中间缓存，不重解析 PCB/固件常量 |
| **B3（无固件契约）** | 30/36 (83.3%) | 6 | 跨域验证但禁用固件契约桥 |

**重解析增益**（B0 vs B2）：+33.3% 检测率，证明磁盘产物重解析能捕获缓存验证遗漏的几何漂移和固件常量篡改。

12 类 mutation 覆盖：GPIO 冲突/strapping、电压/电流超限、电路断连、PCB 尺寸/孔位/接口漂移、固件契约/常量漂移、外壳壁厚、安装孔越界。

## 研究方向

本项目作为 Vibe Device 研究框架的首个案例，探索 AI 辅助嵌入式设计中的跨域一致性验证方法。核心主张：

- **显式契约** + **权威工具原生产物重解析**能降低跨固件/PCB/机械域的漂移
- Mutation benchmark 量化重解析相对缓存验证的检测增益
- 可复现的生成与验证流水线

详细研究设计、RQ、贡献边界、消融实验、可证伪条件见 `paper/vibe_device_research_blueprint.md`。

当前状态：工程闭环完成，mutation benchmark 运行，等待第二设备案例（拓扑明显不同）后再进入论文写作。

## License

MIT (prototype research code; not for production use)