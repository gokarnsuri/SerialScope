// SerialScope example: JSON over USB serial with simulated data.
#include <math.h>
void setup() {
  Serial.begin(115200);
}
void loop() {
  float t = millis() / 1000.0;
  Serial.printf("{\"demo_temperature\":%.2f,\"demo_humidity\":%.2f,\"demo_light\":%.2f}\n",
                24.0+2.0*sin(t/4.0), 55.0+5.0*cos(t/5.0), 450.0+80.0*sin(t/3.0));
  delay(250);
}
