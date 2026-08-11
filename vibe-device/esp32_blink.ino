// ESP32 LED 闪烁 - 目标: 2Hz (每秒亮灭各一次)
// Bug: delay 参数错误,实际只有 1Hz

#define LED_PIN 2  // ESP32 内置LED
unsigned long blink_count = 0;
unsigned long start_time = 0;

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  start_time = millis();
  Serial.println("=== LED Blink Test ===");
  Serial.println("Target: 2Hz (500ms per cycle)");
}

void loop() {
  digitalWrite(LED_PIN, HIGH);
  delay(500);  // BUG: 应该是 250ms
  digitalWrite(LED_PIN, LOW);
  delay(500);  // BUG: 应该是 250ms
  
  blink_count++;
  
  // 每秒报告一次实际频率
  if (millis() - start_time >= 1000) {
    float actual_freq = blink_count / ((millis() - start_time) / 1000.0);
    Serial.print("Blinks in last second: ");
    Serial.print(blink_count);
    Serial.print(" | Actual frequency: ");
    Serial.print(actual_freq, 2);
    Serial.println(" Hz");
    
    blink_count = 0;
    start_time = millis();
  }
}