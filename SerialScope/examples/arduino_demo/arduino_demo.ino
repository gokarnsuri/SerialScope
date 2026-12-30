// SerialScope example: simulated signals, not actual sensor readings.
// Open at 115200 baud. Connect the board and watch the demo_* graphs.
#include <math.h>

void setup() {
  Serial.begin(115200);
}

void loop() {
  float t = millis() / 1000.0;
  Serial.print("demo_temperature:");
  Serial.print(24.0 + 2.0 * sin(t / 4.0), 2);
  Serial.print(",demo_humidity:");
  Serial.print(55.0 + 5.0 * cos(t / 5.0), 2);
  Serial.print(",demo_light:");
  Serial.println(450.0 + 80.0 * sin(t / 3.0), 2);
  delay(250);
}
