#pragma once

#include <cstdint>

namespace TempDisplayControl {

// 传感器状态
enum class SensorStatus : uint8_t {
  UNINITIALIZED = 0,
  READY = 1,
  READING = 2,
  ERROR = 3
};

// 显示状态
enum class DisplayStatus : uint8_t {
  UNINITIALIZED = 0,
  READY = 1,
  UPDATING = 2,
  ERROR = 3
};

// 设备状态
struct DeviceState {
  SensorStatus sensor_status;
  DisplayStatus display_status;
  float temperature_c;
  float humidity_percent;
  uint32_t last_sensor_read_ms;
  uint32_t last_display_update_ms;
  uint16_t error_count;
  bool sensor_initialized;
  bool display_initialized;
  
  DeviceState()
    : sensor_status(SensorStatus::UNINITIALIZED),
      display_status(DisplayStatus::UNINITIALIZED),
      temperature_c(0.0f),
      humidity_percent(0.0f),
      last_sensor_read_ms(0),
      last_display_update_ms(0),
      error_count(0),
      sensor_initialized(false),
      display_initialized(false) {}
};

// 状态机接口（纯逻辑，由硬件适配层实现）
class IHardwareAdapter {
public:
  virtual ~IHardwareAdapter() = default;
  
  // 时间
  virtual uint32_t get_millis() const = 0;
  
  // 传感器初始化
  virtual bool init_sensor() = 0;
  
  // 读取传感器（温度 °C，湿度 %）
  virtual bool read_sensor(float& temp, float& humid) = 0;
  
  // 显示器初始化
  virtual bool init_display() = 0;
  
  // 更新显示内容
  virtual void update_display(float temp, float humid, SensorStatus status) = 0;
  
  // 串口输出
  virtual void log(const char* message) = 0;
};

// 状态机逻辑
class TempDisplayStateMachine {
private:
  DeviceState state_;
  IHardwareAdapter& hw_;
  const uint32_t sensor_interval_ms_;
  const uint32_t display_interval_ms_;
  
public:
  TempDisplayStateMachine(
    IHardwareAdapter& hw,
    uint32_t sensor_interval_ms = 2000,
    uint32_t display_interval_ms = 1000
  ) : hw_(hw),
      sensor_interval_ms_(sensor_interval_ms),
      display_interval_ms_(display_interval_ms) {}
  
  const DeviceState& get_state() const { return state_; }
  
  void init() {
    hw_.log("TempDisplay: Initializing...");
    
    // 初始化传感器
    if (hw_.init_sensor()) {
      state_.sensor_initialized = true;
      state_.sensor_status = SensorStatus::READY;
      hw_.log("TempDisplay: Sensor initialized");
    } else {
      state_.sensor_status = SensorStatus::ERROR;
      hw_.log("TempDisplay: Sensor init failed");
    }
    
    // 初始化显示器
    if (hw_.init_display()) {
      state_.display_initialized = true;
      state_.display_status = DisplayStatus::READY;
      hw_.log("TempDisplay: Display initialized");
    } else {
      state_.display_status = DisplayStatus::ERROR;
      hw_.log("TempDisplay: Display init failed");
    }
  }
  
  void loop() {
    const uint32_t now = hw_.get_millis();
    
    // 采样传感器
    if (state_.sensor_initialized && 
        (now - state_.last_sensor_read_ms >= sensor_interval_ms_)) {
      state_.sensor_status = SensorStatus::READING;
      
      float temp, humid;
      if (hw_.read_sensor(temp, humid)) {
        state_.temperature_c = temp;
        state_.humidity_percent = humid;
        state_.sensor_status = SensorStatus::READY;
        state_.last_sensor_read_ms = now;
      } else {
        state_.sensor_status = SensorStatus::ERROR;
        state_.error_count++;
        hw_.log("TempDisplay: Sensor read failed");
      }
    }
    
    // 更新显示
    if (state_.display_initialized &&
        (now - state_.last_display_update_ms >= display_interval_ms_)) {
      state_.display_status = DisplayStatus::UPDATING;
      hw_.update_display(
        state_.temperature_c,
        state_.humidity_percent,
        state_.sensor_status
      );
      state_.display_status = DisplayStatus::READY;
      state_.last_display_update_ms = now;
    }
  }
};

} // namespace TempDisplayControl