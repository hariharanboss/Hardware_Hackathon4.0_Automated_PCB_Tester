#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Stepper.h>
#include <stdio.h>
#include <string.h>
#include <math.h>

// ================================================
// PIN MAP (TWILIGHT-Pinout.pdf)
// ================================================
#define OLED_SDA 4              // J3
#define OLED_SCL 5              // J3
#define OLED_ADDRESS 0x3C

const int PROBE_A_PIN = 6;      // J18 via R6 (sends)
const int PROBE_B_PIN = 10;     // J19 via R7 (receives)
const int ELBOW_A_PIN = 27;     // J6 (probe A elbow, moves)
const int ELBOW_B_PIN = 26;     // J7 (probe B elbow)
const int Z_PIN = 28;           // J8 (lift, shared)

// Library order is IN1, IN3, IN2, IN4
const int STEPS_PER_REV = 2048;
Stepper stepA(STEPS_PER_REV, 11, 25, 12, 0);   // J4 (probe A base)
Stepper stepB(STEPS_PER_REV, 3, 8, 7, 9);      // J5 (probe B base)

// ================================================
// TEST SETTINGS
// ================================================
const char NET_TEST[] = "BAT+";     // the net you call J1-R1

const int SERVO_MIN = 20;           // probe A elbow, first point
const int SERVO_MAX = 50;           // probe A elbow, last point
const int STEPPER_MIN = 0;          // probe A base, degrees
const int STEPPER_MAX = 10;         // probe A base, degrees
const int POINTS = SERVO_MAX - SERVO_MIN + 1;   // 31

const int PROBE_B_ELBOW_DEG = 90;   // TODO: probe B elbow angle
const float PROBE_B_BASE_DEG = 0;   // TODO: probe B base angle

const int Z_UP = 60;                // TODO: probe lifted
const int Z_DOWN = 110;             // TODO: probe on pad

const int SERVO_STEP_MS = 40;       // slow servo movement
const int MOVE_PAUSE_MS = 500;      // pause after each motor moves
const int WAIT_MS = 2000;           // wait before each test
const int TEST_MS = 2000;           // test duration per point
const int PASS_PERCENT = 80;        // readings that must agree

// ================================================
// PWM (MG90S, 50 Hz, 14-bit)
// ================================================
const int PWM_FREQ = 50;
const int PWM_RESOLUTION = 14;

uint32_t angleToDuty(int angle) {
  angle = constrain(angle, 0, 180);
  uint32_t pulseUs = map(angle, 0, 180, 500, 2400);
  return (pulseUs * 16383UL) / 20000UL;
}

int currentElbowA = 0;
int currentElbowB = 0;
int currentZ = 0;

void driveSmooth(int pin, int &current, int target) {
  int step = (target >= current) ? 1 : -1;
  while (current != target) {
    current += step;
    ledcWrite(pin, angleToDuty(current));
    delay(SERVO_STEP_MS);
  }
}

// ================================================
// STEPPER (degrees, tracked in whole steps)
// ================================================
long currentStepsA = 0;
long currentStepsB = 0;

void stepperToDeg(Stepper &m, long &current, float deg) {
  long target = lround(deg * STEPS_PER_REV / 360.0);
  m.step(target - current);
  current = target;
}

// ================================================
// OLED
// ================================================
Adafruit_SSD1306 display(128, 64, &Wire, -1);
bool oledAvailable = false;

void showLines(const char* title, const char* l1, const char* l2,
               const char* l3, const char* l4) {
  if (!oledAvailable) return;
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.println(title);
  display.drawLine(0, 10, 127, 10, SSD1306_WHITE);
  display.setCursor(0, 14);
  display.println(l1);
  display.setCursor(0, 26);
  display.println(l2);
  display.setCursor(0, 38);
  display.println(l3);
  display.setCursor(0, 50);
  display.println(l4);
  display.display();
}

// ================================================
// NETLIST STORAGE (same protocol as before)
// ================================================
#define MAX_PADS 64
#define MAX_LINE_LENGTH 128

struct Pad {
  char name[12];
  char net[12];
  float x;
  float y;
};

Pad pads[MAX_PADS];
int padCount = 0;
bool uploadStarted = false;
bool netlistReady = false;
bool testStarted = false;

char serialBuffer[MAX_LINE_LENGTH];
int serialIndex = 0;

void handleLine(char* line) {
  if (strcmp(line, "BEGIN") == 0) {
    padCount = 0;
    uploadStarted = true;
    netlistReady = false;
    testStarted = false;
    Serial.println("ACK BEGIN");
    return;
  }

  if (strncmp(line, "PAD,", 4) == 0) {
    if (!uploadStarted || netlistReady) {
      Serial.println("ERR SEND BEGIN FIRST");
      return;
    }
    if (padCount >= MAX_PADS) {
      Serial.println("ERR FULL");
      return;
    }
    Pad p = {};
    int parsed = sscanf(line, "PAD,%11[^,],%11[^,],%f,%f",
                        p.name, p.net, &p.x, &p.y);
    if (parsed != 4) {
      Serial.println("ERR INVALID PAD");
      return;
    }
    pads[padCount++] = p;
    Serial.println("ACK PAD");
    return;
  }

  if (strcmp(line, "END") == 0) {
    if (!uploadStarted) {
      Serial.println("ERR SEND BEGIN FIRST");
      return;
    }
    netlistReady = true;
    uploadStarted = false;
    Serial.print("ACK END ");
    Serial.println(padCount);
    return;
  }

  Serial.println("ERR UNKNOWN");
}

void readSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      serialBuffer[serialIndex] = '\0';
      if (serialIndex > 0 && serialBuffer[serialIndex - 1] == '\r') {
        serialBuffer[serialIndex - 1] = '\0';
      }
      if (serialIndex > 0) handleLine(serialBuffer);
      serialIndex = 0;
    } else if (serialIndex < MAX_LINE_LENGTH - 1) {
      serialBuffer[serialIndex++] = c;
    } else {
      serialIndex = 0;
      Serial.println("ERR LINE TOO LONG");
    }
  }
}

void printNetlist() {
  Serial.println("---- NETLIST RECEIVED ----");
  for (int i = 0; i < padCount; i++) {
    Serial.printf("%s  net=%s  x=%.2f  y=%.2f\n",
                  pads[i].name, pads[i].net, pads[i].x, pads[i].y);
  }
  Serial.println("--------------------------");
}

// Show the received nets on the OLED, 4 nets per page, 2.5 s each
void showNetlistOLED() {
  if (!oledAvailable) return;

  char nets[MAX_PADS][12];
  int netCount = 0;
  for (int i = 0; i < padCount; i++) {
    bool seen = false;
    for (int n = 0; n < netCount; n++) {
      if (strcmp(nets[n], pads[i].net) == 0) { seen = true; break; }
    }
    if (!seen) strcpy(nets[netCount++], pads[i].net);
  }

  for (int start = 0; start < netCount; start += 4) {
    char lines[4][24] = {"", "", "", ""};
    for (int k = 0; k < 4 && start + k < netCount; k++) {
      int n = start + k;
      char joined[24] = "";
      for (int i = 0; i < padCount; i++) {
        if (strcmp(pads[i].net, nets[n]) == 0) {
          if (strlen(joined) + strlen(pads[i].name) + 1 < sizeof(joined)) {
            strcat(joined, pads[i].name);
            strcat(joined, " ");
          }
        }
      }
      snprintf(lines[k], sizeof(lines[k]), "%s: %s", nets[n], joined);
    }
    char title[24];
    snprintf(title, sizeof(title), "NETLIST %d/%d", padCount, netCount);
    showLines(title, lines[0], lines[1], lines[2], lines[3]);
    delay(2500);
  }
}

int findPadsOnNet(const char* net, int *idx, int max) {
  int n = 0;
  for (int i = 0; i < padCount && n < max; i++) {
    if (strcmp(pads[i].net, net) == 0) idx[n++] = i;
  }
  return n;
}

// ================================================
// CONTINUITY CHECK
// ================================================
bool isConnected() {
  digitalWrite(PROBE_A_PIN, HIGH);
  delayMicroseconds(200);
  bool received = (digitalRead(PROBE_B_PIN) == HIGH);
  digitalWrite(PROBE_A_PIN, LOW);
  delayMicroseconds(200);
  return received;
}

void testFor(unsigned long ms, int &hits, int &total) {
  hits = 0;
  total = 0;
  unsigned long end = millis() + ms;
  while (millis() < end) {
    total++;
    if (isConnected()) hits++;
  }
}

// ================================================
// SCAN: one point at a time, compared with the netlist
// ================================================
void runScan() {
  int idx[2];
  if (findPadsOnNet(NET_TEST, idx, 2) < 2) {
    Serial.println("ERR: test net needs 2 pads");
    showLines("TEST ERROR", "Net not found:", NET_TEST, "", "");
    return;
  }

  // Expected result from the netlist: two pads on one net must connect
  bool expected = (strcmp(pads[idx[0]].net, pads[idx[1]].net) == 0);
  char pair[24];
  snprintf(pair, sizeof(pair), "%s - %s", pads[idx[0]].name, pads[idx[1]].name);
  char expText[24];
  snprintf(expText, sizeof(expText), "Expect: %s", expected ? "CONNECTED" : "OPEN");

  showLines("CHECKING NET", NET_TEST, pair, expText, "Starting...");
  delay(2000);

  int passCount = 0;

  for (int i = 0; i < POINTS; i++) {
    int servoDeg = SERVO_MIN + i;
    int stepDeg = STEPPER_MIN + (i * (STEPPER_MAX - STEPPER_MIN)) / (POINTS - 1);

    // Motion order: stepper A, elbow A, elbow B, then Z down
    showLines("MOVING", NET_TEST, pair, "Stepper A...", "");
    stepperToDeg(stepA, currentStepsA, stepDeg);
    delay(MOVE_PAUSE_MS);

    showLines("MOVING", NET_TEST, pair, "Elbow A...", "");
    driveSmooth(ELBOW_A_PIN, currentElbowA, servoDeg);
    delay(MOVE_PAUSE_MS);

    showLines("MOVING", NET_TEST, pair, "Elbow B...", "");
    driveSmooth(ELBOW_B_PIN, currentElbowB, PROBE_B_ELBOW_DEG);
    delay(MOVE_PAUSE_MS);

    showLines("MOVING", NET_TEST, pair, "Z down...", "");
    driveSmooth(Z_PIN, currentZ, Z_DOWN);

    // Wait 2 s, then test for 2 s
    char l1[24], l2[24], l3[24];
    snprintf(l1, sizeof(l1), "Servo %d  Step %d", servoDeg, stepDeg);
    showLines("WAITING", NET_TEST, pair, l1, "Settling 2 s...");
    delay(WAIT_MS);

    int hits, total;
    testFor(TEST_MS, hits, total);
    bool measured = (total > 0) && (hits * 100 / total >= PASS_PERCENT);

    bool pass = (measured == expected);
    if (pass) passCount++;

    snprintf(l2, sizeof(l2), "Measured: %s", measured ? "CONNECTED" : "OPEN");
    snprintf(l3, sizeof(l3), "Expect: %s", expected ? "CONNECTED" : "OPEN");
    showLines(pass ? "PASS" : "FAIL", l1, l2, l3,
              pass ? "Matches netlist" : "Does NOT match");

    Serial.printf("Point %2d  servo=%d  step=%d  measured=%s  expected=%s  %s  (%d/%d)\n",
                  i + 1, servoDeg, stepDeg,
                  measured ? "CONNECTED" : "OPEN",
                  expected ? "CONNECTED" : "OPEN",
                  pass ? "PASS" : "FAIL", hits, total);

    // Lift before the next point
    driveSmooth(Z_PIN, currentZ, Z_UP);
    delay(2000);
  }

  char summary[24];
  snprintf(summary, sizeof(summary), "%d of %d match", passCount, POINTS);
  bool allOk = (passCount == POINTS);

  Serial.printf("RESULT: %s  (%s)\n", summary,
                allOk ? "CIRCUIT CORRECT" : "MISMATCH FOUND");
  showLines("FINAL RESULT", NET_TEST, summary,
            allOk ? "CIRCUIT CORRECT" : "MISMATCH FOUND", "Press RESET to rerun");
}

// ================================================
// SETUP / LOOP
// ================================================
void setup() {
  Serial.begin(115200);

  pinMode(PROBE_A_PIN, OUTPUT);
  digitalWrite(PROBE_A_PIN, LOW);
  pinMode(PROBE_B_PIN, INPUT);

  stepA.setSpeed(10);
  stepB.setSpeed(10);

  if (!ledcAttach(ELBOW_A_PIN, PWM_FREQ, PWM_RESOLUTION) ||
      !ledcAttach(ELBOW_B_PIN, PWM_FREQ, PWM_RESOLUTION) ||
      !ledcAttach(Z_PIN, PWM_FREQ, PWM_RESOLUTION)) {
    Serial.println("Failed to attach LEDC PWM");
    while (true);
  }

  // Start with the probe lifted, elbow A at the first point
  currentElbowA = SERVO_MIN;
  ledcWrite(ELBOW_A_PIN, angleToDuty(currentElbowA));
  currentElbowB = PROBE_B_ELBOW_DEG;
  ledcWrite(ELBOW_B_PIN, angleToDuty(currentElbowB));
  currentZ = Z_UP;
  ledcWrite(Z_PIN, angleToDuty(currentZ));

  // Probe B base is fixed; move it once at startup
  stepperToDeg(stepB, currentStepsB, PROBE_B_BASE_DEG);

  Wire.begin(OLED_SDA, OLED_SCL);
  oledAvailable = display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS);

  showLines("PCB TESTER", "ESP32-C5 READY", "WAITING FOR PCB", "Send file from PC", "");
  Serial.println("PCB TESTER READY - SEND PCB FILE FROM PC");
}

void loop() {
  readSerial();

  if (netlistReady && !testStarted) {
    testStarted = true;
    printNetlist();
    showNetlistOLED();
    showLines("NETLIST OK", "Checking", NET_TEST, "net now", "");
    delay(2000);
    runScan();
  }
}
