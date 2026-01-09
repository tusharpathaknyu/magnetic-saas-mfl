/*
 * Magnetic Fingerprint Streamer - ESP32 Hall Sensor Firmware
 * 
 * Streams SS49E Hall sensor readings over USB Serial at configurable sample rate.
 * Output format: CSV (timestamp_us,adc_raw)
 * 
 * Wiring (SS49E - flat face toward you, leads down):
 *   - Left pin (VCC)  → ESP32 3.3V
 *   - Middle pin (GND) → ESP32 GND  
 *   - Right pin (OUT)  → ESP32 GPIO34 (or other ADC1 pin)
 *   - Add 100nF capacitor between VCC and GND close to sensor
 * 
 * ADC1 pins (recommended, no WiFi conflict): GPIO32, 33, 34, 35, 36, 39
 */

// ============== CONFIGURATION ==============
#define HALL_SENSOR_PIN 34      // ADC1 pin (input-only pins: 34, 35, 36, 39)
#define SAMPLE_RATE_HZ 500      // Target sample rate (200-1000 Hz recommended)
#define SERIAL_BAUD 115200      // Serial baud rate
#define ADC_RESOLUTION 12       // ESP32 ADC resolution (12-bit = 0-4095)
#define ADC_ATTEN ADC_11db      // Attenuation for full 0-3.3V range

// ============== DERIVED CONSTANTS ==============
const uint32_t SAMPLE_INTERVAL_US = 1000000 / SAMPLE_RATE_HZ;

// ============== STATE ==============
uint32_t lastSampleTime = 0;
uint32_t sampleCount = 0;
bool streaming = true;

void setup() {
  // Initialize serial
  Serial.begin(SERIAL_BAUD);
  while (!Serial) {
    delay(10);
  }
  
  // Configure ADC
  analogReadResolution(ADC_RESOLUTION);
  analogSetAttenuation(ADC_ATTEN);
  analogSetPinAttenuation(HALL_SENSOR_PIN, ADC_ATTEN);
  
  // Print header info
  Serial.println("# Magnetic Fingerprint Streamer v1.0");
  Serial.println("# Format: timestamp_us,adc_raw");
  Serial.print("# Sample rate: ");
  Serial.print(SAMPLE_RATE_HZ);
  Serial.println(" Hz");
  Serial.print("# ADC pin: GPIO");
  Serial.println(HALL_SENSOR_PIN);
  Serial.println("# Commands: START, STOP, STATUS");
  Serial.println("# ---");
  
  // Give time for serial monitor to connect
  delay(100);
  
  lastSampleTime = micros();
}

void loop() {
  // Check for serial commands
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toUpperCase();
    
    if (cmd == "START") {
      streaming = true;
      sampleCount = 0;
      Serial.println("# STREAMING STARTED");
    } 
    else if (cmd == "STOP") {
      streaming = false;
      Serial.println("# STREAMING STOPPED");
      Serial.print("# Total samples: ");
      Serial.println(sampleCount);
    }
    else if (cmd == "STATUS") {
      Serial.print("# Streaming: ");
      Serial.println(streaming ? "ON" : "OFF");
      Serial.print("# Samples: ");
      Serial.println(sampleCount);
      Serial.print("# Uptime: ");
      Serial.print(millis() / 1000);
      Serial.println(" sec");
    }
  }
  
  // Sampling loop with precise timing
  if (streaming) {
    uint32_t now = micros();
    
    // Handle micros() overflow (happens every ~70 minutes)
    if (now < lastSampleTime) {
      lastSampleTime = now;
    }
    
    if (now - lastSampleTime >= SAMPLE_INTERVAL_US) {
      // Read ADC
      uint16_t adcRaw = analogRead(HALL_SENSOR_PIN);
      
      // Send CSV line: timestamp_us,adc_raw
      Serial.print(now);
      Serial.print(",");
      Serial.println(adcRaw);
      
      sampleCount++;
      lastSampleTime += SAMPLE_INTERVAL_US;
      
      // Prevent drift accumulation if we're falling behind
      if (now - lastSampleTime > SAMPLE_INTERVAL_US * 10) {
        lastSampleTime = now;
      }
    }
  }
}

