#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_SHT31.h>
#include <Adafruit_SSD1306.h>
#include "temp_display_control.hpp"
#include "temp_display_contract.hpp"

using namespace TempDisplayControl;

// 硬件配置（从契约导入）
constexpr uint8_t I2C_SDA_PIN = device_contract::i2c_sda_gpio;
constexpr uint8_t I2C_SCL_PIN = device_contract::i2c_scl_gpio;

constexpr uint32_t SENSOR_INTERVAL_MS = device_contract::sensor_sample_interval_ms;
constexpr uint32_t DISPLAY_INTERVAL_MS = device_contract::display_update_interval_ms;
constexpr uint32_t SERIAL_BAUD = device_contract::serial_baud;

// OLED 显示参数
constexpr uint8_t SCREEN_WIDTH = 128;
constexpr uint8_t SCREEN_HEIGHT = 64;
constexpr int8_t OLED_RESET = -1; // 共享复位
constexpr uint8_t SCREEN_ADDRESS = 0x3C;

// Arduino 硬件适配器
class ArduinoHardwareAdapter : public IHardwareAdapter {
private:
  Adafruit_SHT31 sht31_;
  Adafruit_SSD1306 display_;
  
public:
  ArduinoHardwareAdapter()
    : display_(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET) {}
  
  uint32_t get_millis() const override {
    return millis();
  }
  
  bool init_sensor() override {
    // 初始化共享 I2C 总线（传感器和显示器共用）
    Wire.setPins(I2C_SDA_PIN, I2C_SCL_PIN);
    Wire.begin();
    
    // 初始化 SHT31（I2C 地址 0x44）
    if (!sht31_.begin(0x44)) {
      Serial.println("SHT31 not found");
      return false;
    }
    
    Serial.println("SHT31 initialized");
    return true;
  }
  
  bool read_sensor(float& temp, float& humid) override {
    temp = sht31_.readTemperature();
    humid = sht31_.readHumidity();
    
    if (isnan(temp) || isnan(humid)) {
      Serial.println("SHT31 read failed");
      return false;
    }
    
    return true;
  }
  
  bool init_display() override {
    // I2C 已在 init_sensor() 中初始化
    // 初始化 SSD1306
    if (!display_.begin(SSD1306_SWITCHCAPVCC, SCREEN_ADDRESS)) {
      Serial.println(F("SSD1306 allocation failed"));
      return false;
    }
    
    display_.clearDisplay();
    display_.setTextSize(1);
    display_.setTextColor(SSD1306_WHITE);
    display_.setCursor(0, 0);
    display_.println(F("TempDisplay"));
    display_.println(F("Initializing..."));
    display_.display();
    
    Serial.println("SSD1306 initialized");
    return true;
  }
  
  void update_display(float temp, float humid, SensorStatus status) override {
    display_.clearDisplay();
    display_.setTextSize(1);
    display_.setCursor(0, 0);
    
    // 标题
    display_.println(F("Temp & Humidity"));
    display_.println();
    
    // 温度（大字体）
    display_.setTextSize(2);
    display_.print(temp, 1);
    display_.println(F(" C"));
    
    // 湿度（大字体）
    display_.print(humid, 0);
    display_.println(F(" %"));
    
    // 传感器状态（小字体）
    display_.setTextSize(1);
    display_.setCursor(0, 56);
    if (status == SensorStatus::ERROR) {
      display_.print(F("Sensor: ERROR"));
    } else {
      display_.print(F("Sensor: OK"));
    }
    
    display_.display();
  }
  
  void log(const char* message) override {
    Serial.println(message);
  }
};

// 全局实例
static ArduinoHardwareAdapter hw_adapter;
static TempDisplayStateMachine state_machine(
  hw_adapter,
  SENSOR_INTERVAL_MS,
  DISPLAY_INTERVAL_MS
);

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(100);
  Serial.println("TempDisplay MVP starting...");
  
  state_machine.init();
}

void loop() {
  state_machine.loop();
  delay(10);
}