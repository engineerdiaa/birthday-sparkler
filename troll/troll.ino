/*
  Bomb countdown troll by @diaawastaken
  github.com/engineerdiaa/birthday-sparkler - MIT license
  Instagram: @diaawastaken. If you post your build, tag me!

  Board: ESP32-S (38-pin, ESP32-D0WD-V3)

  Press the button -> the clock runs from 23:59:50 to 00:00:00 while the buzzer
  beeps faster and higher, like a bomb. Then 3 s of silence... and the middle
  finger with circus music.

  Same wiring as the New Year's version: screen, button, buzzer and LEDs.
  Press the button at any time to stop it.

  Arduino IDE: board "ESP32 Dev Module". Libraries: Adafruit SSD1306, Adafruit GFX.
*/
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <esp_timer.h>
#include "troll_frames.h"

// ===================== SETTINGS =====================
const uint32_t SILENCE_MS = 3000;      // 00:00:00 stays on the screen, dead quiet, for this long
const int SONG_PLAYS = 2;              // the show ends after the song has played this many times
// How fast the screen redraws itself. Faster = less flicker and splitting on camera.
// 0x80 is the normal speed, 0xF0 the fastest. Still see bands moving? Try 0xE0, 0xD0, 0xC0...
const uint8_t SCREEN_SPEED = 0xF0;
const bool RGB_COMMON_ANODE  = false;  // true if the LEDs' longest leg goes to 3V3
const bool BUZZER_IS_PASSIVE = true;   // false = active buzzer (one tone, rhythm only)

// ===================== PINS =====================
const int PIN_BUTTON = 27;   // button to GND
const int PIN_BUZZER = 19;   // 2N2222 base via 220 ohm; the buzzer runs from 5 V
const int PIN_LED[3][3] = {  // R, G, B of each LED, every leg through its own 220 ohm
  {32, 33, 25},              // LED 1
  {14, 13, 23},              // LED 2
  {17, 16,  4},              // LED 3
};
const int PIN_SDA = 21;
const int PIN_SCL = 22;
const int PIN_OLD_ARC = 26;  // not used here. Held off in case the arc module is still wired up

const int CH_BUZZER = 2, CH_LED = 4;   // LEDC channels; the LEDs use 4 to 12
const uint32_t COUNTDOWN_MS = 10000;

Adafruit_SSD1306 display(128, 64, &Wire, -1);

enum State { READY, COUNTDOWN, SILENCE, SHOW, DONE };
volatile State state = READY;
volatile uint32_t stateStart = 0;

// ===================== BOMB BEEPS =====================
// Each beep comes sooner and higher than the last one. The final half second is one long scream.
struct Beep { uint16_t at, len, hz; };
const uint32_t SCREAM_AT_MS = COUNTDOWN_MS - 500;
Beep beeps[80];
int beepCount = 0;

void planBeeps() {
  uint32_t t = 0;
  while (t < SCREAM_AT_MS && beepCount < 80) {
    uint32_t gap = max((COUNTDOWN_MS - t) / 10, (uint32_t)70);   // 1 s apart at first, 70 ms at the end
    uint32_t len = min(gap / 2, (uint32_t)90);
    beeps[beepCount++] = {(uint16_t)t, (uint16_t)len, (uint16_t)(1000 + t * 3 / 20)};   // 1000 Hz up to 2400 Hz
    t += gap;
  }
}

uint32_t bombSound(uint32_t t) {       // 0 = silent
  if (t >= SCREAM_AT_MS) return 2500 + (t - SCREAM_AT_MS);       // 2500 Hz up to 3000 Hz
  for (int i = beepCount - 1; i >= 0; i--) {
    if (t >= beeps[i].at) return t < beeps[i].at + beeps[i].len ? beeps[i].hz : 0;
  }
  return 0;
}

// ===================== CIRCUS MUSIC =====================
// Entry of the Gladiators, Julius Fucik, 1897 (public domain), an octave up for the buzzer
struct Note { uint16_t hz; uint8_t eighths; };
const uint16_t N_G5 = 784, N_GS5 = 831, N_A5 = 880, N_AS5 = 932, N_B5 = 988, N_C6 = 1047, N_CS6 = 1109, N_D6 = 1175, N_DS6 = 1245, N_E6 = 1319,
               N_F6 = 1397, N_FS6 = 1480, N_G6 = 1568, N_GS6 = 1661, N_A6 = 1760, N_AS6 = 1865, N_B6 = 1976, N_C7 = 2093, N_CS7 = 2217, N_D7 = 2349;
const uint32_t EIGHTH_MS = 2 * FRAME_MS;          // tied to the animation, so the hand stays on the beat
const Note CIRCUS[] = {
  {N_G5, 1}, {N_GS5, 1}, {N_A5, 1}, {N_AS5, 1}, {N_B5, 1}, {N_C6, 1}, {N_CS6, 1}, {N_D6, 1},         // run-up, the finger comes out
  {N_DS6, 1}, {N_E6, 1}, {N_F6, 1}, {N_FS6, 1}, {N_G6, 1}, {N_GS6, 1}, {N_A6, 1}, {N_B6, 1},
  {N_C7, 2}, {N_B6, 2}, {N_AS6, 1}, {N_B6, 1}, {N_AS6, 1}, {N_A6, 1},                            // doo doo doodle-oodle
  {N_GS6, 2}, {N_G6, 2}, {N_FS6, 2}, {N_G6, 2},                                              // doo doo doo doo
  {N_A6, 2}, {N_GS6, 2}, {N_G6, 1}, {N_GS6, 1}, {N_G6, 1}, {N_FS6, 1},
  {N_F6, 2}, {N_E6, 2}, {N_DS6, 2}, {N_E6, 2},
  {N_G6, 1}, {0, 1}, {N_F6, 1}, {N_F6, 1}, {N_CS6, 2}, {N_D6, 2},
  {N_G6, 1}, {0, 1}, {N_F6, 1}, {N_F6, 1}, {N_CS6, 2}, {N_D6, 2},
  {N_B5, 1}, {N_C6, 1}, {N_CS6, 1}, {N_D6, 1}, {N_DS6, 1}, {N_E6, 1}, {N_F6, 1}, {N_FS6, 1},
  {N_G6, 1}, {N_GS6, 1}, {N_A6, 1}, {N_B6, 1}, {N_A6, 2}, {N_G6, 2},
  {N_C7, 2}, {N_B6, 2}, {N_AS6, 1}, {N_B6, 1}, {N_AS6, 1}, {N_A6, 1},
  {N_GS6, 2}, {N_G6, 2}, {N_FS6, 2}, {N_G6, 2},
  {N_A6, 2}, {N_GS6, 2}, {N_G6, 1}, {N_GS6, 1}, {N_G6, 1}, {N_FS6, 1},
  {N_F6, 2}, {N_E6, 2}, {N_DS6, 2}, {N_E6, 2},
  {N_D6, 2}, {N_D6, 1}, {N_D6, 1}, {N_A6, 2}, {N_D6, 2},
  {N_DS6, 2}, {N_DS6, 1}, {N_DS6, 1}, {N_AS6, 4},
  {N_B6, 1}, {N_D7, 1}, {N_CS7, 1}, {N_C7, 1}, {N_B6, 2}, {N_A6, 2},
  {N_G6, 2}, {0, 6},
};
uint32_t songMs = 0;         // length of one play, worked out in setup()

uint32_t circusSound(uint32_t t) {
  t %= songMs;
  for (const Note &n : CIRCUS) {
    uint32_t len = n.eighths * EIGHTH_MS;
    if (t < len) return t < len - 30 ? n.hz : 0;   // short, bouncy notes
    t -= len;
  }
  return 0;
}

// Runs every 10 ms by itself, so drawing the screen never makes the sound stutter
void soundTick(void *) {
  static uint32_t playing = 0;
  State s = state;
  uint32_t t = millis() - stateStart, hz = 0;
  if (s == COUNTDOWN && t < COUNTDOWN_MS) hz = bombSound(t);
  else if (s == SHOW) hz = circusSound(t);
  if (hz == playing) return;
  playing = hz;
  if (BUZZER_IS_PASSIVE) ledcWriteTone(PIN_BUZZER, hz);
  else digitalWrite(PIN_BUZZER, hz ? HIGH : LOW);
}

// ===================== LEDS =====================
void rgb(int led, uint8_t r, uint8_t g, uint8_t b) {
  if (RGB_COMMON_ANODE) { r = 255 - r; g = 255 - g; b = 255 - b; }
  ledcWrite(PIN_LED[led][0], r);
  ledcWrite(PIN_LED[led][1], g);
  ledcWrite(PIN_LED[led][2], b);
}

void ledsOff() { for (int i = 0; i < 3; i++) rgb(i, 0, 0, 0); }

void bombLeds(uint32_t t) {            // red, together with every beep
  static int lit = -1;
  int on = bombSound(t) ? 1 : 0;
  if (t < 30) lit = -1;
  if (on == lit) return;
  lit = on;
  for (int i = 0; i < 3; i++) rgb(i, on ? 255 : 0, 0, 0);
}

void circusLeds(uint32_t t) {          // red, yellow and blue chase each other on the beat
  static const uint8_t COLOURS[3][3] = {{255, 0, 0}, {255, 140, 0}, {0, 40, 255}};
  static int lastBeat = -1;
  int beat = t / (2 * EIGHTH_MS);
  if (beat == lastBeat) return;
  lastBeat = beat;
  for (int i = 0; i < 3; i++) { const uint8_t *c = COLOURS[(i + beat) % 3]; rgb(i, c[0], c[1], c[2]); }
}

// ===================== SCREEN =====================
void showFrame(const uint8_t *frame) {
  display.clearDisplay();
  display.drawBitmap(0, 0, frame, 128, 64, SSD1306_WHITE);
  display.display();
}

void centered(const char *text, int y, int size) {
  display.setTextSize(size);
  display.setCursor((128 - (int)strlen(text) * 6 * size + size) / 2, y);
  display.print(text);
}

void screen(const char *big, int size, const char *small) {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  centered(big, 24 - size * 4, size);
  centered(small, 50, 1);
  display.display();
}

// ===================== BUTTON =====================
bool buttonPressed() {       // true once per press, debounced
  static bool stable = HIGH, last = HIGH;
  static uint32_t changed = 0;
  bool raw = digitalRead(PIN_BUTTON);
  if (raw != last) { last = raw; changed = millis(); }
  if (raw != stable && millis() - changed > 40) {
    stable = raw;
    return stable == LOW;
  }
  return false;
}

// ===================== STATES =====================
int shownFrame = -1;

void enter(State s, uint32_t start) {
  bool showOver = (state == SHOW);
  state = READY;             // silent while the two values below change
  stateStart = start;
  state = s;
  shownFrame = -1;
  if (s != SHOW) ledsOff();
  if (s == READY) screen("READY", 3, "Press the red button");
  if (s == DONE && !showOver) screen("STOP", 4, "Press to reset");   // after the show the last picture stays
}

void setup() {
  pinMode(PIN_OLD_ARC, OUTPUT);
  digitalWrite(PIN_OLD_ARC, LOW);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  if (BUZZER_IS_PASSIVE) { ledcAttachChannel(PIN_BUZZER, 1000, 10, CH_BUZZER); ledcWriteTone(PIN_BUZZER, 0); }
  else { pinMode(PIN_BUZZER, OUTPUT); digitalWrite(PIN_BUZZER, LOW); }
  for (int i = 0; i < 9; i++) ledcAttachChannel(PIN_LED[i / 3][i % 3], 5000, 8, CH_LED + i);
  ledsOff();
  planBeeps();
  for (const Note &n : CIRCUS) songMs += n.eighths * EIGHTH_MS;

  Wire.begin(PIN_SDA, PIN_SCL);
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C, true, false);
  display.ssd1306_command(SSD1306_SETDISPLAYCLOCKDIV);
  display.ssd1306_command(SCREEN_SPEED);
  display.ssd1306_command(SSD1306_SETPRECHARGE);              // shorter pause per line, also faster
  display.ssd1306_command(0x22);
  enter(READY, millis());

  esp_timer_handle_t timer;
  esp_timer_create_args_t args = {};
  args.callback = soundTick;
  args.name = "sound";
  ESP_ERROR_CHECK(esp_timer_create(&args, &timer));
  ESP_ERROR_CHECK(esp_timer_start_periodic(timer, 10000));
}

void loop() {
  bool pressed = buttonPressed();
  uint32_t now = millis(), t = now - stateStart;
  int f = shownFrame;

  switch (state) {
    case READY:
      if (pressed) enter(COUNTDOWN, now);
      break;

    case COUNTDOWN:
      if (pressed) { enter(DONE, now); break; }
      if (t >= COUNTDOWN_MS) { enter(SILENCE, stateStart + COUNTDOWN_MS); break; }
      bombLeds(t);
      f = t / 1000;
      if (f != shownFrame) { shownFrame = f; showFrame(CLOCK_FRAMES[f]); }
      break;

    case SILENCE:                               // 00:00:00, lights out, no sound
      if (pressed) { enter(DONE, now); break; }
      if (t >= SILENCE_MS) { enter(SHOW, stateStart + SILENCE_MS); break; }
      if (shownFrame != 10) { shownFrame = 10; showFrame(CLOCK_FRAMES[10]); }
      break;

    case SHOW:
      if (pressed || t >= SONG_PLAYS * songMs) { enter(DONE, now); break; }
      circusLeds(t);
      f = t / FRAME_MS;                         // picked by the clock, so it stays on the beat
      if (f >= HAND_FRAME_COUNT) f = HAND_LOOP_START + (f - HAND_LOOP_START) % (HAND_FRAME_COUNT - HAND_LOOP_START);
      if (f != shownFrame) { shownFrame = f; showFrame(HAND_FRAMES[f]); }
      break;

    case DONE:                                  // the finger stays on the screen
      if (pressed) enter(READY, now);
      break;
  }
}
