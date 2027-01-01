/*
  New Year's countdown by @diaawastaken
  github.com/engineerdiaa/birthday-sparkler - MIT license
  Instagram: @diaawastaken. If you post your build, tag me!

  Board: ESP32-S (38-pin, ESP32-D0WD-V3)

  Press the button -> the clock runs from 23:59:50 to 00:00:00. Then fireworks and
  2026... two hands play "6-7" with the 6 and a 7, throw the 6 away and slam the 7
  in: 2027. A sparkler writes "Happy New Year" in front of more fireworks. The LEDs
  flicker, and the buzzer plays along, then plays Auld Lang Syne.

  Same wiring as the birthday version, without the servo, lighter and arc.
  Press the button during the show to stop it.

  Arduino IDE: board "ESP32 Dev Module". Libraries: Adafruit SSD1306, Adafruit GFX.
*/
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <esp_timer.h>
#include "new_year_frames.h"

// ===================== SETTINGS =====================
#ifndef START_SECOND
#define START_SECOND 50                // the clock starts at 23:59:50. Anything from 50 to 59
#endif
const int SONG_PLAYS = 2;              // the show ends after the song has played this many times
// How fast the screen redraws itself. Faster = less flicker and splitting on camera.
// 0x80 is the normal speed, 0xF0 the fastest. Still see bands moving? Try 0xE0, 0xD0, 0xC0...
const uint8_t SCREEN_SPEED = 0xF0;
const bool RGB_COMMON_ANODE  = false;  // true if the LEDs' longest leg goes to 3V3
const bool BUZZER_IS_PASSIVE = true;   // false = active buzzer (one tone, rhythm only)
static_assert(START_SECOND >= 50 && START_SECOND <= 59, "START_SECOND must be 50 to 59");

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
const uint32_t COUNTDOWN_MS = (60 - START_SECOND) * 1000;

Adafruit_SSD1306 display(128, 64, &Wire, -1);

enum State { READY, COUNTDOWN, SHOW, DONE };
volatile State state = READY;
volatile uint32_t stateStart = 0;

// ===================== SOUND =====================
struct Note { uint16_t hz; uint8_t quarters; };   // length in quarter-beats
const uint16_t N_G5 = 784, N_A5 = 880, N_C6 = 1047, N_D6 = 1175, N_E6 = 1319, N_G6 = 1568, N_A6 = 1760, N_C7 = 2093;
const uint32_t QUARTER_BEAT_MS = 110;             // smaller = faster
const Note AULD_LANG_SYNE[] = {
  {N_G5, 4},                                                                  // should
  {N_C6, 6}, {N_C6, 2}, {N_C6, 4}, {N_E6, 4}, {N_D6, 6}, {N_C6, 2}, {N_D6, 4}, {N_E6, 4},   // auld acquaintance be forgot, and
  {N_C6, 6}, {N_C6, 2}, {N_E6, 4}, {N_G6, 4}, {N_A6, 12}, {N_A6, 4},                        // never brought to mind? should
  {N_G6, 6}, {N_E6, 2}, {N_E6, 4}, {N_C6, 4}, {N_D6, 6}, {N_C6, 2}, {N_D6, 4}, {N_E6, 4},   // auld acquaintance be forgot, and
  {N_C6, 6}, {N_A5, 2}, {N_A5, 4}, {N_G5, 4}, {N_C6, 12}, {N_A6, 4},                        // days of auld lang syne? for
  {N_G6, 6}, {N_E6, 2}, {N_E6, 4}, {N_C6, 4}, {N_D6, 6}, {N_C6, 2}, {N_D6, 4}, {N_A6, 4},   // auld lang syne, my dear, for
  {N_G6, 6}, {N_E6, 2}, {N_E6, 4}, {N_G6, 4}, {N_A6, 12}, {N_C7, 4},                        // auld lang syne, we'll
  {N_G6, 6}, {N_E6, 2}, {N_E6, 4}, {N_C6, 4}, {N_D6, 6}, {N_C6, 2}, {N_D6, 4}, {N_E6, 4},   // take a cup of kindness yet, for
  {N_C6, 6}, {N_A5, 2}, {N_A5, 4}, {N_G5, 4}, {N_C6, 12},                                   // auld lang syne
};
const int NOTE_COUNT = sizeof(AULD_LANG_SYNE) / sizeof(AULD_LANG_SYNE[0]);
uint32_t songMs = 0;         // length of one play, worked out in setup()

uint32_t countdownSound(uint32_t t) {         // a beep every second, higher for the last 3
  return t % 1000 < 100 ? (COUNTDOWN_MS - t <= 3000 ? 1500 : 1000) : 0;
}

const uint32_t SONG_AT_MS = SLAM_AT_MS + 350;     // right after the 7 lands

uint32_t showSound(uint32_t t) {              // t = ms after midnight
  if (t < 700) return 2000;                                   // midnight!
  if (t >= BOB_AT_MS && t < THROW_AT_MS) {                    // "six", "seven", "six", "seven"
    uint32_t i = (t - BOB_AT_MS) / BOB_HALF_MS, p = (t - BOB_AT_MS) % BOB_HALF_MS;
    return p < 190 ? (i % 2 ? 1050 : 700) + p * 2 : 0;        // each hand has its own "boing" as it goes up
  }
  if (t >= THROW_AT_MS + 150 && t < THROW_AT_MS + 600) return 2600 - (t - THROW_AT_MS - 150) * 4;   // the 6 flies off
  if (t >= SLAM_AT_MS && t < SLAM_AT_MS + 200) {              // the 7 slams in
    uint32_t x = (t / 12 + 1) * 2654435761u;
    x ^= x >> 15;
    return 200 + x % 500;
  }
  if (t < FIRE_SOUND_END_MS) {                                       // fireworks
    for (int i = sizeof(ROCKETS) / sizeof(ROCKETS[0]) - 1; i >= 0; i--) {
      uint32_t up = ROCKETS[i].launch, bang = ROCKETS[i].burst;
      if (t >= bang && t < bang + 280) {                      // bang, then crackle
        uint32_t x = (t / 12 + 1) * 2654435761u;
        x ^= x >> 15;
        if ((x >> 8) % 280 < t - bang) return 0;              // more gaps as it dies away
        return 200 + x % 900;
      }
      if (t >= up && t < bang) return 1000 + 1800 * (t - up) / (bang - up);   // whistle going up
    }
    return 0;
  }
  if (t < SONG_AT_MS) return 0;
  t = (t - SONG_AT_MS) % songMs;                              // Auld Lang Syne
  for (int i = 0; i < NOTE_COUNT; i++) {
    uint32_t len = AULD_LANG_SYNE[i].quarters * QUARTER_BEAT_MS;
    if (t < len) return t < len - 25 ? AULD_LANG_SYNE[i].hz : 0;   // small gap between notes
    t -= len;
  }
  return 0;
}

// Runs every 10 ms by itself, so drawing the screen never makes the music stutter
void soundTick(void *) {
  static uint32_t playing = 0;
  State s = state;
  uint32_t t = millis() - stateStart, hz = 0;
  if (s == COUNTDOWN && t < COUNTDOWN_MS) hz = countdownSound(t);
  else if (s == SHOW) hz = showSound(t);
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

void ledHue(int led, int hue) {   // bright colour wheel, hue 0..767
  uint8_t up = hue % 256, down = 255 - up;
  if (hue < 256)      rgb(led, down, up, 0);
  else if (hue < 512) rgb(led, 0, down, up);
  else                rgb(led, up, 0, down);
}

// All three flash white with every firework. In between, each one flickers on its own.
// While the hands play "6-7", LED 1 lights for the 6 and LED 3 for the 7.
bool fireworkAt(uint32_t t) {
  const int count = sizeof(FLASHES) / sizeof(FLASHES[0]);
  const uint32_t end = SHOW_FRAME_COUNT * FRAME_MS;
  if (t >= end) t = end - LOOP_MS + (t - end) % LOOP_MS;      // the picture repeats, so do the flashes
  for (int i = 0; i < count; i++) if (t >= FLASHES[i] && t < FLASHES[i] + 120u) return true;
  return false;
}

void ledsUpdate(uint32_t t) {
  static uint32_t next[3];
  static bool flashing = false;
  static int lastBob = -1;
  if (t >= BOB_AT_MS && t < THROW_AT_MS) {
    int bob = (t - BOB_AT_MS) / BOB_HALF_MS;
    if (bob == lastBob) return;
    lastBob = bob;
    ledsOff();
    if (bob % 2) rgb(2, 0, 60, 255);
    else rgb(0, 255, 60, 0);
    return;
  }
  lastBob = -1;
  bool flash = t < 120 || (t >= CLOCK_BURST_MS && t < CLOCK_BURST_MS + 120)
            || (t >= SLAM_AT_MS && t < SLAM_AT_MS + 200) || fireworkAt(t);
  if (flash) {
    if (!flashing) for (int i = 0; i < 3; i++) rgb(i, 255, 255, 255);
    flashing = true;
    return;
  }
  uint32_t now = millis();
  for (int i = 0; i < 3; i++) {
    if (!flashing && (int32_t)(now - next[i]) < 0) continue;
    next[i] = now + random(50, 180);
    if (random(4) == 0) rgb(i, 0, 0, 0);
    else ledHue(i, random(768));
  }
  flashing = false;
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
  if (s == READY || s == DONE) ledsOff();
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
  randomSeed(esp_random());
  for (const Note &n : AULD_LANG_SYNE) songMs += n.quarters * QUARTER_BEAT_MS;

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

  switch (state) {
    case READY:
      if (pressed) enter(COUNTDOWN, now);
      break;

    case COUNTDOWN: {
      if (pressed) { enter(DONE, now); break; }
      if (t >= COUNTDOWN_MS) { enter(SHOW, stateStart + COUNTDOWN_MS); break; }   // exactly on the second
      int f = START_SECOND - 50 + t / 1000;
      if (f != shownFrame) { shownFrame = f; showFrame(CLOCK_FRAMES[f]); }
      break;
    }

    case SHOW: {
      if (pressed || t >= SONG_AT_MS + SONG_PLAYS * songMs) { enter(DONE, now); break; }
      ledsUpdate(t);
      int f = t / FRAME_MS;                     // picked by the clock, so it stays in time with the sound
      if (f >= SHOW_FRAME_COUNT) f = SHOW_LOOP_START + (f - SHOW_LOOP_START) % (SHOW_FRAME_COUNT - SHOW_LOOP_START);
      if (f != shownFrame) { shownFrame = f; showFrame(SHOW_FRAMES[f]); }
      break;
    }

    case DONE:
      if (pressed) enter(READY, now);
      break;
  }
}
