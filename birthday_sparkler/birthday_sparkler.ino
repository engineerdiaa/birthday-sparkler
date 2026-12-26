/*
  Happy Birthday sparkler lighter by @diaawastaken
  github.com/engineerdiaa/birthday-sparkler - MIT license
  Instagram: @diaawastaken. If you post your build, tag me!

  Board: ESP32-S (38-pin, ESP32-D0WD-V3)

  Press the button -> 10 s countdown. By 7 s left the servo has pressed the
  lighter, the arc lights the gas and the sparklers catch. At 0 the servo lets
  go and the RGB LEDs, the song and the hug animation all start.

  Pressing the button again at any time stops everything: arc off, gas off.

  Arduino IDE: board "ESP32 Dev Module". Libraries: Adafruit SSD1306, Adafruit GFX.
*/
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Fonts/FreeSansBold18pt7b.h>
#include <esp_timer.h>
#include <esp_system.h>

// ===================== WHICH VERSION =====================
// 1 = Happy Birthday    2 = We Wish You a Merry Christmas    3 = Jingle Bells
// It picks the song, the animation and the LED colours. Everything else is the same.
#define VERSION 1

#if VERSION == 1
#include "hug_frames.h"      // birthday hat, confetti, "Happy Birthday"
#elif VERSION == 2 || VERSION == 3
#include "xmas_frames.h"     // Santa hat, snow, "Happy Holidays"
#else
#error "VERSION must be 1, 2 or 3"
#endif

// ===================== SETTINGS YOU WILL CHANGE =====================

// true = the arc fires during the countdown. false = rehearsal: everything runs,
// the arc never fires and the READY screen says REHEARSAL. The ARM switch still cuts the arc power.
const bool ARC_ENABLED = true;

// Servo angles. Find them with the Serial Monitor (115200 baud): on the READY
// screen type an angle such as 60 and Enter. It goes there for 4 s, then back.
const int SERVO_REST_DEG  = 90;   // not touching the lighter
const int SERVO_PRESS_DEG = 180;  // lighter fully pressed
const int SERVO_DEG_PER_S = 150;  // servo speed: gentle, so its current does not pull the 5 V down (90 deg in 0.6 s)

// Timing, in milliseconds. The ignition runs inside the countdown and is timed
// backwards from 0, so the servo lets go and the show starts exactly at 0.
const uint32_t COUNTDOWN_MS      = 10000;  // 10 .. 1
const uint32_t GAS_BEFORE_ARC_MS = 3000;   // lighter fully pressed -> 3 s of gas -> arc (2 s was too short to light)
const uint32_t ARC_MS            = 1500;   // arc on for 1.5 s (0.5 s did not always light it)
const uint32_t FLAME_MS          = 2500;   // measured: flame held 2.5 s, then 0: servo lets go
                                           // and the show starts at once (no wait for the servo)
const uint32_t SHOW_MS           = 60000;  // lights, song and hug

const bool RGB_COMMON_ANODE  = false;  // true if the LEDs' longest leg goes to 3V3
const bool BUZZER_IS_PASSIVE = true;   // false = active buzzer (one tone, rhythm only)

// ===================== PINS =====================
const int PIN_BUTTON = 27;   // button to GND
const int PIN_ARC    = 26;   // IRLZ44N gate via 220 ohm (HIGH = arc on), 10k pulldown
const int PIN_SERVO  = 18;
const int PIN_BUZZER = 19;   // 2N2222 base via 220 ohm; the buzzer runs from 5 V
const int PIN_LED[3][3] = {  // R, G, B of each LED, every leg through its own 220 ohm
  {32, 33, 25},              // LED 1
  {14, 13, 23},              // LED 2
  {17, 16,  4},              // LED 3
};
const int PIN_SDA    = 21;
const int PIN_SCL    = 22;

// ===================== SAFETY LIMITS =====================
const uint32_t MAX_GAS_BEFORE_ARC_MS = 4000;   // unlit gas collects and flashes when lit
const uint32_t MAX_GAS_TOTAL_MS      = 12000;  // hardware timer lets go of the lighter after this
const uint32_t SERVO_TRAVEL_MS = abs(SERVO_PRESS_DEG - SERVO_REST_DEG) * 1000 / SERVO_DEG_PER_S;
static_assert(GAS_BEFORE_ARC_MS + SERVO_TRAVEL_MS <= MAX_GAS_BEFORE_ARC_MS,
              "Too much unlit gas before the arc. Start the arc sooner.");
static_assert(SERVO_TRAVEL_MS + GAS_BEFORE_ARC_MS + ARC_MS + FLAME_MS < MAX_GAS_TOTAL_MS,
              "The lighter would be held down too long.");
static_assert(SERVO_REST_DEG != SERVO_PRESS_DEG, "Set the two servo angles.");
static_assert(SERVO_TRAVEL_MS + GAS_BEFORE_ARC_MS + ARC_MS + FLAME_MS <= COUNTDOWN_MS,
              "Gas, arc and flame must fit inside the countdown.");

// When each step happens, in ms after the button press (3000 / 6000 / 7500 now)
const uint32_t GAS_AT_MS     = COUNTDOWN_MS - (GAS_BEFORE_ARC_MS + ARC_MS + FLAME_MS);
// The servo starts early so the lighter is fully pressed at GAS_AT_MS. That is also
// between two beeps, so the servo and the buzzer never start together.
const uint32_t SERVO_AT_MS   = GAS_AT_MS - SERVO_TRAVEL_MS;
const uint32_t ARC_ON_AT_MS  = GAS_AT_MS + GAS_BEFORE_ARC_MS;
const uint32_t ARC_OFF_AT_MS = ARC_ON_AT_MS + ARC_MS;

// LEDC channels, spaced out so servo, buzzer and LEDs use different timers
const int CH_SERVO = 0, CH_BUZZER = 2, CH_LED = 4;   // the LEDs use 4 to 12

Adafruit_SSD1306 display(128, 64, &Wire, -1);
esp_timer_handle_t gasCutoff;

enum State { READY, COUNTDOWN, SHOW, DONE };
State state = READY;
uint32_t stateStart = 0;
uint8_t ignition = 0;        // inside the countdown: 0 waiting, 1 gas, 2 arc on, 3 flame
int shownNumber = -1;

// ===================== OUTPUTS =====================
void servoWrite(float deg) {  // jumps straight there
  uint32_t us = 500 + (uint32_t)(constrain(deg, 0.0f, 180.0f) * (1900.0f / 180.0f));
  ledcWrite(PIN_SERVO, (us * 65536UL) / 20000UL);      // 50 Hz, 16 bit
}

// Slow moves: servoMoveTo() sets the goal, servoUpdate() (every loop) walks there
// at SERVO_DEG_PER_S.
volatile float servoPos = SERVO_REST_DEG;
volatile float servoTarget = SERVO_REST_DEG;
uint32_t servoLastMs = 0;

void servoMoveTo(int deg) { servoTarget = constrain(deg, 0, 180); }

void servoUpdate() {
  uint32_t now = millis();
  float step = (now - servoLastMs) * (SERVO_DEG_PER_S / 1000.0f);
  servoLastMs = now;
  float pos = servoPos, target = servoTarget;
  if (pos == target) return;
  if (fabsf(target - pos) <= step) pos = target;
  else pos += (target > pos) ? step : -step;
  servoPos = pos;
  servoWrite(pos);
}

void arcWrite(bool on) {
  digitalWrite(PIN_ARC, (on && ARC_ENABLED) ? HIGH : LOW);
}

void makeSafe() {            // arc off first, then gas off at full speed (stops, safety cutoff)
  arcWrite(false);
  servoTarget = SERVO_REST_DEG;
  servoPos = SERVO_REST_DEG;
  servoWrite(SERVO_REST_DEG);
}

void onGasCutoff(void *) { makeSafe(); }   // runs even if the main loop hangs

void buzz(uint32_t hz) {     // 0 = silent
  if (BUZZER_IS_PASSIVE) ledcWriteTone(PIN_BUZZER, hz);
  else digitalWrite(PIN_BUZZER, hz ? HIGH : LOW);
}

void rgb(int led, uint8_t r, uint8_t g, uint8_t b) {
  if (RGB_COMMON_ANODE) { r = 255 - r; g = 255 - g; b = 255 - b; }
  ledcWrite(PIN_LED[led][0], r);
  ledcWrite(PIN_LED[led][1], g);
  ledcWrite(PIN_LED[led][2], b);
}

void ledsOff() { for (int i = 0; i < 3; i++) rgb(i, 0, 0, 0); }

void ledHue(int led, int hue) {   // bright colour wheel, hue 0..767
  uint8_t up = hue % 256, down = 255 - up;
  if (hue < 256)      rgb(led, down, up, 0);
  else if (hue < 512) rgb(led, 0, down, up);
  else                rgb(led, up, 0, down);
}

// ===================== SCREEN =====================
bool busOn = false;

void stopDisplayBus() {      // before the arc: its noise on SDA/SCL can hang the chip
  if (busOn) Wire.end();
  busOn = false;
  pinMode(PIN_SDA, INPUT_PULLUP);
  pinMode(PIN_SCL, INPUT_PULLUP);
}

void startDisplay() {
  if (!busOn) busOn = Wire.begin(PIN_SDA, PIN_SCL);
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C, true, false);
  Wire.setTimeOut(50);
}

void centered(const char *text, int y, int size) {
  display.setTextSize(size);
  display.setCursor((128 - (int)strlen(text) * 6 * size + size) / 2, y);
  display.print(text);
}

void screen(const char *big, int size, const char *small) {   // black on white
  display.fillScreen(SSD1306_WHITE);
  display.setTextColor(SSD1306_BLACK);
  int bigY = small[0] ? 24 - size * 4 : 32 - size * 4;
  centered(big, bigY, size);
  if (small[0]) centered(small, 50, 1);
  display.display();
}

// Countdown: the number sits in a ring that is full at 10 and burns away
// counterclockwise like a fuse, gone when "1" ends. A few flickering sparks
// mark the burning end. Black on white, like the other screens.
const int RING_CX = 64, RING_CY = 32, RING_OUT = 31, RING_IN = 26;

uint32_t sparkSeed = 1;
uint32_t sparkRand() {             // xorshift32: same sparks in the preview script
  sparkSeed ^= sparkSeed << 13;
  sparkSeed ^= sparkSeed >> 17;
  sparkSeed ^= sparkSeed << 5;
  return sparkSeed;
}

void drawSparks(int hx, int hy, uint32_t frame) {
  sparkSeed = frame * 2654435761u + 12345u;
  for (int i = 0; i < 5; i++) {                       // short streaks
    float a = (sparkRand() % 360) * DEG_TO_RAD;
    int r0 = 3 + sparkRand() % 2;
    int r1 = r0 + 1 + sparkRand() % 3;
    display.drawLine(hx + lroundf(r0 * cosf(a)), hy + lroundf(r0 * sinf(a)),
                     hx + lroundf(r1 * cosf(a)), hy + lroundf(r1 * sinf(a)), SSD1306_BLACK);
  }
  for (int i = 0; i < 3; i++) {                       // loose embers
    float a = (sparkRand() % 360) * DEG_TO_RAD;
    int r = 6 + sparkRand() % 3;
    display.drawPixel(hx + lroundf(r * cosf(a)), hy + lroundf(r * sinf(a)), SSD1306_BLACK);
  }
}

void drawNumber(int n) {
  char t[4];
  snprintf(t, sizeof t, "%d", n);
  display.setFont(&FreeSansBold18pt7b);
  display.setTextSize(1);
  display.setTextColor(SSD1306_BLACK);
  int16_t x1, y1;
  uint16_t w, h;
  display.getTextBounds(t, 0, 0, &x1, &y1, &w, &h);
  display.setCursor(RING_CX - (int)w / 2 - x1, RING_CY - (int)h / 2 - y1);
  display.print(t);
  display.setFont(nullptr);     // back to the built-in font for the other screens
}

void drawCountdown(int left, uint32_t elapsed) {
  display.fillScreen(SSD1306_WHITE);
  // What is left runs clockwise from 12 o'clock to the burning end, which
  // travels counterclockwise round the ring.
  float left_angle = TWO_PI * (1.0f - (float)elapsed / COUNTDOWN_MS);
  for (int dy = -RING_OUT; dy <= RING_OUT; dy++) {
    for (int dx = -RING_OUT; dx <= RING_OUT; dx++) {
      int d2 = dx * dx + dy * dy;
      // half-pixel radii give a round edge with no bumps at 3, 6, 9, 12 o'clock
      if (d2 > RING_OUT * RING_OUT + RING_OUT || d2 < RING_IN * RING_IN - RING_IN + 1) continue;
      float a = atan2f((float)dx, (float)-dy);      // clockwise from 12 o'clock
      if (a < 0) a += TWO_PI;
      if (a < left_angle) display.drawPixel(RING_CX + dx, RING_CY + dy, SSD1306_BLACK);
    }
  }
  float mid = (RING_OUT + RING_IN) / 2.0f;
  int hx = RING_CX + lroundf(mid * sinf(left_angle));
  int hy = RING_CY - lroundf(mid * cosf(left_angle));
  display.fillCircle(hx, hy, 2, SSD1306_BLACK);     // the glowing end
  drawSparks(hx, hy, elapsed / 33);
  drawNumber(left);
  display.display();
}

void showHugFrame(uint8_t f) {
  display.clearDisplay();
  display.drawBitmap(0, 0, HUG_FRAMES[f], 128, 64, SSD1306_WHITE);
  display.display();
}

// ===================== SONGS =====================
struct Note { uint16_t hz; uint8_t quarters; };   // length in quarter-beats
const uint16_t N_G5 = 784, N_A5 = 880, N_B5 = 988, N_C6 = 1047, N_D6 = 1175, N_E6 = 1319, N_F6 = 1397, N_G6 = 1568;
const Note BIRTHDAY[] = {     // Happy Birthday to You
  {N_G5, 3}, {N_G5, 1}, {N_A5, 4}, {N_G5, 4}, {N_C6, 4}, {N_B5, 8},
  {N_G5, 3}, {N_G5, 1}, {N_A5, 4}, {N_G5, 4}, {N_D6, 4}, {N_C6, 8},
  {N_G5, 3}, {N_G5, 1}, {N_G6, 4}, {N_E6, 4}, {N_C6, 4}, {N_B5, 4}, {N_A5, 8},
  {N_F6, 3}, {N_F6, 1}, {N_E6, 4}, {N_C6, 4}, {N_D6, 4}, {N_C6, 8},
  {0, 8}                                          // pause, then repeat
};
const Note WE_WISH_YOU[] = {  // We Wish You a Merry Christmas
  {N_G5, 4}, {N_C6, 4}, {N_C6, 2}, {N_D6, 2}, {N_C6, 2}, {N_B5, 2}, {N_A5, 4}, {N_A5, 4},   // we wish you a merry Christmas
  {N_A5, 4}, {N_D6, 4}, {N_D6, 2}, {N_E6, 2}, {N_D6, 2}, {N_C6, 2}, {N_B5, 4}, {N_G5, 4},   // we wish you a merry Christmas
  {N_G5, 4}, {N_E6, 4}, {N_E6, 2}, {N_F6, 2}, {N_E6, 2}, {N_D6, 2}, {N_C6, 4}, {N_A5, 4},   // we wish you a merry Christmas
  {N_G5, 2}, {N_G5, 2}, {N_A5, 4}, {N_D6, 4}, {N_B5, 4}, {N_C6, 8},                         // and a happy new year
  {N_G5, 4}, {N_C6, 4}, {N_C6, 4}, {N_C6, 4}, {N_B5, 8},                                    // good tidings we bring
  {N_B5, 4}, {N_C6, 4}, {N_B5, 4}, {N_A5, 4}, {N_G5, 8},                                    // to you and your kin
  {N_D6, 4}, {N_E6, 4}, {N_D6, 4}, {N_C6, 4}, {N_G6, 4}, {N_G5, 4},                         // good tidings for Christmas
  {N_G5, 2}, {N_G5, 2}, {N_A5, 4}, {N_D6, 4}, {N_B5, 4}, {N_C6, 8},                         // and a happy new year
  {0, 8}
};
const Note JINGLE_BELLS[] = { // Jingle Bells, the chorus
  {N_B5, 4}, {N_B5, 4}, {N_B5, 8}, {N_B5, 4}, {N_B5, 4}, {N_B5, 8},                         // jingle bells, jingle bells
  {N_B5, 4}, {N_D6, 4}, {N_G5, 6}, {N_A5, 2}, {N_B5, 16},                                   // jingle all the way
  {N_C6, 4}, {N_C6, 4}, {N_C6, 6}, {N_C6, 2}, {N_C6, 4}, {N_B5, 4}, {N_B5, 4}, {N_B5, 2}, {N_B5, 2},   // oh what fun it is to ride in a
  {N_B5, 4}, {N_A5, 4}, {N_A5, 4}, {N_B5, 4}, {N_A5, 8}, {N_D6, 8},                         // one-horse open sleigh, hey!
  {N_B5, 4}, {N_B5, 4}, {N_B5, 8}, {N_B5, 4}, {N_B5, 4}, {N_B5, 8},                         // jingle bells, jingle bells
  {N_B5, 4}, {N_D6, 4}, {N_G5, 6}, {N_A5, 2}, {N_B5, 16},                                   // jingle all the way
  {N_C6, 4}, {N_C6, 4}, {N_C6, 6}, {N_C6, 2}, {N_C6, 4}, {N_B5, 4}, {N_B5, 4}, {N_B5, 2}, {N_B5, 2},   // oh what fun it is to ride in a
  {N_D6, 4}, {N_D6, 4}, {N_C6, 4}, {N_A5, 4}, {N_G5, 12},                                   // one-horse open sleigh
  {0, 4}
};
struct Song { const Note *notes; uint8_t len; uint32_t quarterBeatMs; };   // smaller ms = faster
#define SONG_ENTRY(notes, ms) { notes, sizeof(notes) / sizeof(notes[0]), ms }
const Song SONGS[] = {
  SONG_ENTRY(BIRTHDAY, 120),
  SONG_ENTRY(WE_WISH_YOU, 90),
  SONG_ENTRY(JINGLE_BELLS, 62),                   // same speed as the 3D printer video
};
const Song &song = SONGS[VERSION - 1];

uint8_t noteIndex, hugFrame;
uint32_t noteStart, ledNext[3], frameNext;
int ledColour[3];
bool noteSounding;

void showStart(uint32_t now) {
  noteIndex = 0;
  noteStart = now;
  noteSounding = true;
  buzz(song.notes[0].hz);
  hugFrame = 0;
  frameNext = now;
  for (int i = 0; i < 3; i++) { ledColour[i] = VERSION == 1 ? i * 256 : i; ledNext[i] = now + i * 70; }
}

void showUpdate(uint32_t now) {
  // Song: a short gap at the end of each note keeps repeated notes apart
  uint32_t len = song.notes[noteIndex].quarters * song.quarterBeatMs;
  if (noteSounding && now - noteStart >= len - 25) { buzz(0); noteSounding = false; }
  if (now - noteStart >= len) {
    noteStart += len;
    noteIndex = (noteIndex + 1) % song.len;
    buzz(song.notes[noteIndex].hz);
    noteSounding = true;
  }
  // Each LED changes at its own random moments, to a colour the others don't have
  for (int i = 0; i < 3; i++) {
    if ((int32_t)(now - ledNext[i]) < 0) continue;
    ledNext[i] = now + random(120, 420);
#if VERSION == 1
    int hue;
    bool taken;
    do {
      hue = random(768);
      taken = false;
      for (int j = 0; j < 3; j++) {               // also moves clearly away from its old colour
        int gap = abs(hue - ledColour[j]);
        if (min(gap, 768 - gap) < 100) taken = true;
      }
    } while (taken);
    ledColour[i] = hue;
    ledHue(i, hue);
#else                                             // Christmas: red, green, warm white
    static const uint8_t XMAS[3][3] = {{255, 0, 0}, {0, 255, 0}, {255, 150, 40}};
    int other1 = ledColour[(i + 1) % 3], other2 = ledColour[(i + 2) % 3], c;
    do c = random(3); while (c == ledColour[i] || (c == other1 && c == other2));   // never all the same
    ledColour[i] = c;
    rgb(i, XMAS[c][0], XMAS[c][1], XMAS[c][2]);
#endif
  }
  // Hug animation, 10 frames per second
  if ((int32_t)(now - frameNext) >= 0) {
    frameNext = now + 100;
    showHugFrame(hugFrame);
    if (++hugFrame >= HUG_FRAME_COUNT) hugFrame = HUG_LOOP_START;
  }
}

// ===================== BUTTON =====================
bool buttonPressed() {       // true once per press, debounced
  static bool stable = HIGH, last = HIGH;
  static uint32_t changed = 0;
  bool raw = LOW;             // servo noise is short: a real press reads LOW every time
  for (int i = 0; i < 8 && raw == LOW; i++) { raw = digitalRead(PIN_BUTTON); delayMicroseconds(50); }
  if (raw != last) { last = raw; changed = millis(); }
  if (raw != stable && millis() - changed > 40) {
    stable = raw;
    return stable == LOW;
  }
  return false;
}

// ===================== WHY DID IT RESTART? =====================
// After an unwanted restart, the cause and the moment show at the top of the READY
// screen, e.g. "POWER DIP 7.4s left". Nothing shows after a normal power-up, the EN
// button, or a complete loss of power.
const uint32_t RUN_MAGIC = 0x5EA7B00C;
RTC_NOINIT_ATTR uint32_t runMagic, runState, runElapsed;   // survives a restart
char restartText[24] = "";

void noteProgress(uint32_t elapsed) {
  runState = state;
  runElapsed = elapsed;
  runMagic = RUN_MAGIC;
}

void readRestartCause() {    // once, in setup()
  const char *why = nullptr;
  switch (esp_reset_reason()) {
    case ESP_RST_BROWNOUT:   why = "POWER DIP"; break;
    case ESP_RST_PANIC:
    case ESP_RST_CPU_LOCKUP: why = "CRASH"; break;
    case ESP_RST_INT_WDT:    why = "HUNG-I"; break;    // interrupts stuck, usually noise
    case ESP_RST_TASK_WDT:   why = "HUNG-T"; break;    // a system task stuck
    case ESP_RST_WDT:        why = "HUNG-W"; break;    // chip stopped completely
    default: break;
  }
  if (why && runMagic == RUN_MAGIC) {
    if (runState == COUNTDOWN && runElapsed <= COUNTDOWN_MS) {
      uint32_t tenths = (COUNTDOWN_MS - runElapsed) / 100;
      snprintf(restartText, sizeof restartText, "%s %u.%us left", why, (unsigned)(tenths / 10), (unsigned)(tenths % 10));
    } else {
      snprintf(restartText, sizeof restartText, "%s in %s", why,
               runState == SHOW ? "show" : runState == DONE ? "stop" : "ready");
    }
  } else if (why) {
    snprintf(restartText, sizeof restartText, "%s", why);
  }
  runMagic = 0;
}

void showRestartCause() {
  if (!restartText[0]) return;
  Serial.println(restartText);
  display.setFont();
  display.setTextSize(1);
  display.setTextColor(SSD1306_BLACK, SSD1306_WHITE);
  display.setCursor(1, 0);
  display.print(restartText);
  display.display();
}

// ===================== STATES =====================
void enter(State s) {
  bool showOver = (state == SHOW);
  state = s;
  stateStart = millis();
  switch (s) {
    case READY:
      makeSafe(); buzz(0); ledsOff();
      screen("READY", 3, ARC_ENABLED ? "Press the red button" : "REHEARSAL - no arc");
      showRestartCause();
      break;
    case COUNTDOWN:
      servoMoveTo(SERVO_REST_DEG);   // in case a servo test was still pressing the lighter
      ignition = 0;
      shownNumber = -1;
      break;
    case SHOW:
      arcWrite(false);
      servoMoveTo(SERVO_REST_DEG);   // lets go of the gas at the slow speed;
      showStart(millis());           // the 12 s cutoff stays armed as a backstop
      break;
    case DONE:
      makeSafe();
      esp_timer_stop(gasCutoff);
      buzz(0); ledsOff();
      if (showOver) break;                        // leave the hug on the screen
      startDisplay();
      screen("STOP", 4, "Press to reset");
      break;
  }
  Serial.printf("State %d\n", (int)s);
}

void calibrateServo() {      // type an angle in the Serial Monitor on the READY screen
  static uint32_t returnAt = 0;
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() && isDigit(line[0])) {
      int deg = constrain((int)line.toInt(), 0, 180);
      Serial.printf("Servo to %d for 4 s\n", deg);
      esp_timer_stop(gasCutoff);
      esp_timer_start_once(gasCutoff, 5000 * 1000ULL);   // lets go even if the code hangs
      servoMoveTo(deg);
      returnAt = millis() + 4000;
    }
  }
  if (returnAt && (int32_t)(millis() - returnAt) >= 0) {
    returnAt = 0;
    servoMoveTo(SERVO_REST_DEG);
  }
}

void setup() {
  pinMode(PIN_ARC, OUTPUT);
  digitalWrite(PIN_ARC, LOW);
  ledcAttachChannel(PIN_SERVO, 50, 16, CH_SERVO);
  servoWrite(SERVO_REST_DEG);
  servoLastMs = millis();

  pinMode(PIN_BUTTON, INPUT_PULLUP);
  if (BUZZER_IS_PASSIVE) ledcAttachChannel(PIN_BUZZER, 1000, 10, CH_BUZZER);
  else pinMode(PIN_BUZZER, OUTPUT);
  buzz(0);
  for (int i = 0; i < 9; i++) ledcAttachChannel(PIN_LED[i / 3][i % 3], 5000, 8, CH_LED + i);
  ledsOff();

  Serial.begin(115200);
  Serial.setTimeout(50);
  randomSeed(esp_random());
  startDisplay();

  esp_timer_create_args_t args = {};
  args.callback = onGasCutoff;
  args.name = "gas_cutoff";
  ESP_ERROR_CHECK(esp_timer_create(&args, &gasCutoff));

  readRestartCause();
  enter(READY);
}

void loop() {
  uint32_t now = millis();
  bool pressed = buttonPressed();
  uint32_t elapsed = now - stateStart;
  servoUpdate();
  noteProgress(elapsed);

  switch (state) {
    case READY:
      calibrateServo();
      if (pressed) enter(COUNTDOWN);
      break;

    case COUNTDOWN: {
      if (pressed) { enter(DONE); break; }                   // stops gas and arc too
      if (elapsed >= COUNTDOWN_MS) { enter(SHOW); break; }   // 0: servo lets go, show starts

      // Ignition, timed back from 0
      if (ignition == 0 && elapsed >= SERVO_AT_MS) {         // 7.6 s left: servo starts, fully pressed at 7
        ignition = 1;
        esp_timer_stop(gasCutoff);
        esp_timer_start_once(gasCutoff, MAX_GAS_TOTAL_MS * 1000ULL);
        servoMoveTo(SERVO_PRESS_DEG);
      }
      if (ignition == 1 && elapsed >= ARC_ON_AT_MS) {        // 4 s left: arc on
        ignition = 2;
        stopDisplayBus();
        arcWrite(true);
      }
      if (ignition == 2 && elapsed >= ARC_OFF_AT_MS) {       // 2.5 s left: arc off, flame
        ignition = 3;
        arcWrite(false);
        delay(20);                                          // let the noise die down
        startDisplay();                                     // recover the screen if noise froze it
      }

      int left = (int)((COUNTDOWN_MS - elapsed + 999) / 1000);   // 10 .. 1
      if (left != shownNumber) {
        shownNumber = left;
        buzz(left <= 3 ? 1500 : 1000);
      }
      if (elapsed % 1000 > 100) buzz(0);

      // The screen is left alone while the arc is on (arc noise upsets I2C);
      // the ring then jumps to where it should be, so its timing never slips.
      static uint32_t lastDraw = 0;
      if (ignition != 2 && millis() - lastDraw >= 33) {     // about 30 frames a second
        lastDraw = millis();
        drawCountdown(left, millis() - stateStart);
      }
      break;
    }

    case SHOW:
      if (pressed || elapsed >= SHOW_MS) enter(DONE);
      else showUpdate(now);
      break;

    case DONE:
      if (pressed) enter(READY);
      break;
  }
}
