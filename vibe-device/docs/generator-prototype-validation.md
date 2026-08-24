# I2C 生成器原型验证报告
**2026-08-24**

## 结论

**匹配度 100%**。生成器从 `spec/temp_display.yaml` 生成的电路与手写 `hardware/temp_display_circuit.py` 的网表结构完全相同。

## 对比结果

| 维度 | 生成版 | 手写版 | 匹配 |
|---|---|---|---|
| 器件数 | 6 | 6 | ✓ |
| 网络数 | 5 | 5 | ✓ |
| 器件 ref | C1, R1, R2, U1, U2, U3 | C1, R1, R2, U1, U2, U3 | ✓ |
| Footprint | （逐一相同） | （逐一相同） | ✓ |
| 网络连接 | 5 nets, 全部连接一致 | 5 nets, 全部连接一致 | ✓ |

唯一差异：U2/U3 的 `value` 字段（描述文本）略有不同，不影响网表功能。

## 提取的拓扑规则（70 行核心逻辑）

1. **电源网络**：+5V_USB / +3V3 / GND（标准命名）
2. **I2C 总线网络**：从 `controller.pins.i2c_sda.net` 和 `i2c_scl.net` 读取名称
3. **控制器连接**：
   - VBUS → +5V_USB
   - 3V3_OUT → +3V3
   - p[13] → GND
   - D4/D5（从 spec 读） → I2C_SDA/SCL
4. **I2C 设备连接**：遍历 `sensor` / `display`，按 `header.pins` 物理顺序连线到 `connections` 指定的网络
5. **上拉电阻**：2.2k，SDA/SCL 各一个到 +3V3
6. **去耦电容**：100nF，+3V3 到 GND
7. **未用引脚**：标记 NC
8. **网络标签**：`net.stub = True` 用于跨域验证

## 泛化能力推断

**可泛化**：
- I2C 总线拓扑（任意数量 I2C 设备）
- 标准电源网（+5V / +3V3 / GND）
- 上拉电阻配置（可参数化阻值）
- 从 spec 的 `connections` 字典自动连线

**需要扩展**：
- **SPI 总线**：CS 引脚独立、MOSI/MISO/SCK 共享
- **GPIO 点对点**：声控灯的 PWM 输出链（MOSFET + LED）
- **ADC 输入**：声控灯的麦克风输入
- **电源链**：如果有 LDO / DC-DC
- **特殊拓扑**：CAN / UART / 差分对

## 下一步路线确认

**自研生成器路线可行**。匹配度 100% 证明拓扑规则可从 spec 提取并编码为生成器。

**立刻做**：
1. 设计第三个设备（BMP280 + WS2812）：混合 I2C + GPIO 拓扑
2. 扩展生成器：添加 GPIO 输出链规则（参考 voice_lamp 的 MOSFET + LED）
3. 测试泛化：生成第三设备电路，验证组合规则是否工作

**如果第三设备失败**：转 atopile 集成方案。但从原型结果看，失败概率低。

## 代码位置

- 生成器原型：[tools/circuit_gen_prototype.py](../tools/circuit_gen_prototype.py)（~110 行）
- 对比脚本：内嵌在上方验证命令中

## 附：验证命令

```bash
# 生成版结构
python tools/circuit_gen_prototype.py

# 手写版结构
python -c "from hardware.temp_display_circuit import *; ..."

# 网络连接对比
python -c "from tools.circuit_gen_prototype import *; ..." | grep Summary
# 输出：Summary: 5 nets identical, 0 nets differ
```
