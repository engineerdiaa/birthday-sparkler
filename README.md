# Birthday Sparkler 🎂🎇

**Made by [@diaawastaken](https://www.instagram.com/diaawastaken/).** Free to build, change and share. If you share the files, keep the credit ([license](#license)). If you build one, tag me, I'd love to see it!

**Press the red button, and it lights the sparklers for you.** An ESP32 counts down from 10 on a small screen, a servo presses a lighter, and an electric arc lights the gas. At zero, the RGB lights, the Happy Birthday song and two hugging bears all start together.

<p align="center">
  <img src="images/countdown_preview.gif" width="400" alt="10 second countdown inside a ring that burns away like a fuse">
  &nbsp;
  <img src="images/hug_preview.gif" width="400" alt="Two bears hug, confetti falls and the words Happy Birthday appear">
</p>

> [!CAUTION]
> **This project uses butane gas, high voltage and burning sparklers.** It can burn you or start a fire. It's for adults who are used to working with electronics. Read the [safety section](#safety) before you connect the arc module or the lighter.

> [!TIP]
> **You don't need any fire to build this.** Leave out the arc module, the lighter and the sparklers, and you still get the countdown, the lights, the song and the hugging bears. It's a safer and much easier build. See [the no-fire version](#the-no-fire-version).

---

## Table of contents

- [What's in this repo](#whats-in-this-repo)
- [Safety](#safety)
- [How it works](#how-it-works)
- [Parts list](#parts-list)
- [The no-fire version](#the-no-fire-version)
- [Wiring](#wiring)
- [Put the code on the ESP32](#put-the-code-on-the-esp32)
- [Build and test, step by step](#build-and-test-step-by-step)
- [Getting the gas to light](#getting-the-gas-to-light)
- [Troubleshooting](#troubleshooting)
- [Make it yours](#make-it-yours)
- [Credits](#credits)
- [License](#license)

---

## What's in this repo

| File | What it is |
| --- | --- |
| [`birthday_sparkler/`](birthday_sparkler/) | The Arduino sketch and its animations. Keep all three files together |
| [`new_year/`](new_year/) | The New Year's version: its own sketch and animation. Keep both files together |
| [`troll/`](troll/) | The troll version: its own sketch and animation. Keep both files together |
| [`firmware/`](firmware/) | Ready-to-flash `.bin` files. No Arduino IDE needed |
| [`kicad/birthday-sparkler-schematic.pdf`](kicad/birthday-sparkler-schematic.pdf) | The full schematic |
| [`kicad/no-fire/sparkler-no-fire-schematic.pdf`](kicad/no-fire/sparkler-no-fire-schematic.pdf) | The no-fire schematic, for the New Year's and troll versions |
| [`kicad/`](kicad/) | The KiCad 10 source files |
| [`tools/`](tools/) | Python scripts that draw the animations and preview the songs |

### The versions

| Version | Song | Animation | Ready-to-flash file | In the sketch |
| --- | --- | --- | --- | --- |
| Birthday | Happy Birthday | Party hat, confetti, "Happy Birthday" | [`birthday.bin`](firmware/birthday.bin) | `#define VERSION 1` |
| Christmas 1 | We Wish You a Merry Christmas | Santa hat, snow, "Happy Holidays" | [`we_wish_you.bin`](firmware/we_wish_you.bin) | `#define VERSION 2` |
| Christmas 2 | Jingle Bells | Santa hat, snow, "Happy Holidays" | [`jingle_bells.bin`](firmware/jingle_bells.bin) | `#define VERSION 3` |
| New Year's (no fire) | Auld Lang Syne | Clock to midnight, fireworks, a 6-7 joke that turns 2026 into 2027, "Happy New Year" | [`new_year_50.bin`](firmware/new_year_50.bin) | Its own sketch: [`new_year.ino`](new_year/new_year.ino) |
| Troll (no fire) | Entry of the Gladiators (the circus song) | Clock to midnight with bomb beeps, 3 s of silence, a dancing middle finger | [`troll.bin`](firmware/troll.bin) | Its own sketch: [`troll.ino`](troll/troll.ino) |

The birthday and Christmas versions use the same wiring and the same sketch. The Christmas ones also use red, green and warm white lights.

### The New Year's version

<p align="center"><img src="images/new_year_preview.gif" width="400" alt="A clock reaches midnight, fireworks go off, two hands swap the 6 of 2026 for a 7, and Happy New Year appears"></p>

Press the button and the clock runs from 23:59:50 to 00:00:00. Fireworks go off and 2026 appears. Two hands play "6-7" with the 6 and a 7, throw the 6 away and slam the 7 in to make 2027. Then a sparkler writes "Happy New Year" in front of more fireworks, with flickering lights and Auld Lang Syne on the buzzer.

It has no servo, arc or lighter. Wire it like [the no-fire schematic](kicad/no-fire/sparkler-no-fire-schematic.pdf). If you already built the full one, nothing needs rewiring. To start the clock closer to midnight, change `START_SECOND` at the top of the sketch. For another year, change `YEAR` in `tools/make_new_year_frames.py`, run it and upload the sketch again.

### The troll version

<p align="center"><img src="images/troll_preview.gif" width="400" alt="A clock reaches midnight, nothing happens for 3 seconds, then a cartoon hand gives the middle finger and dances"></p>

It starts just like the New Year's version, but the beeps get faster and higher like a movie bomb. At 00:00:00 everything goes quiet for 3 seconds. Then the middle finger cranks up and dances to circus music.

Same wiring as the New Year's version: [the no-fire schematic](kicad/no-fire/sparkler-no-fire-schematic.pdf). To change the pause, edit `SILENCE_MS` at the top of the sketch.

---

## Safety

- **Have an adult in charge, and a fire extinguisher within reach** that's marked safe for electrical fires (CO2 or dry powder). Keep children, pets, hair, curtains and paper well away.
- **Never use water on this while it's powered.** Water and electricity can give you a shock. If something catches fire, turn the power off first if you can do it safely, then use the extinguisher. If it spreads, get out and call the fire service.
- **Put used sparklers in a metal bucket of dry sand.** They stay very hot after they go out.
- **Use it outdoors if you can,** or in a large, well-aired room with nothing flammable above or around it.
- **Never leave it unattended** with a lighter or sparklers in place.
- **The arc is thousands of volts.** Never touch the module, its thin output wires or the tips while the power is on. Turn the **power supply off** before you move anything.
- **Air the area out after every failed try.** Butane is heavier than air, so it stays low around the lighter, and the next spark can light all of it at once.
- **Keep the sparklers away from the lighter's tank.** They burn at over 1000 °C and drop hot pieces. Angle them away and put a piece of metal in between.
- **Don't put hot glue on the lighter.** Heat can crack the tank. Hold it with a printed holder or zip ties.
- **Keep the ARM switch off** until the moment you want the arc.
- **To stop, press the red button again.** The arc turns off and the servo lets go of the lighter.
- Check your local rules on sparklers. You build and use this at your own risk.

---

## How it works

```mermaid
flowchart LR
    BTN["Red button"] --> ESP["ESP32"]
    ESP --> OLED["OLED screen<br/>countdown + bears"]
    ESP --> SERVO["SG90 servo<br/>presses the lighter"]
    ESP --> FET["IRLZ44N"] --> ARC["Arc module"]
    PSU["5 V supply"] --> ARM["ARM switch"] --> ARC
    SERVO --> GAS["Gas"]
    GAS --> FIRE["Flame"]
    ARC --> FIRE
    FIRE --> SP["Sparklers"]
    ESP --> LED["3 RGB LEDs"]
    ESP --> BUZ["Buzzer"]
```

| Countdown | What happens |
| --- | --- |
| 10 s | You press the button |
| 7.6 s left | The servo starts moving |
| 7 s left | The lighter is fully pressed and the gas flows |
| 4 s left | The arc turns on for 1.5 s. The picture freezes on purpose, because the arc's noise can jam the screen |
| 2.5 s left | The arc turns off and the flame lights the sparklers |
| 0 | The servo lets go. Lights, song and bears start, and run for 60 s |

A separate timer inside the ESP32 also lets go of the lighter after 12 s, whatever the main code is doing.

---

## Parts list

| Qty | Part | Notes |
| :-: | --- | --- |
| 1 | ESP32 dev board, 38 pins | Classic ESP32, not S2, S3 or C3 |
| 1 | 0.96" OLED, 128 × 64, I2C | SSD1306, address 0x3C |
| 1 | SG90 servo | Presses the lighter |
| 1 | High-voltage arc module | The type that runs from about 5 V. Check the voltage printed on yours |
| 1 | IRLZ44N MOSFET | Switches the arc module |
| 1 | 2N2222 transistor | Drives the buzzer |
| 1 | Passive buzzer | Passive, so it can play notes |
| 3 | RGB LEDs, **common cathode** | The longest leg goes to GND |
| 2 | 1N5819 diodes | A 1N4007 also works at the buzzer |
| 11 | 220 Ω resistors | 9 for the LEDs, 1 for the 2N2222, 1 for the IRLZ44N |
| 1 | 10 kΩ resistor | Keeps the arc off while the ESP32 starts |
| 1 | 470 µF capacitor, 10 V or more | Next to the servo |
| 1 | Push button | The red one |
| 1 | On/off switch (**ARM**) | In the arc's power wire, so use one rated for at least 3 A |
| 1 | 5 V supply, 3 to 5 A | A bench supply is ideal |
| 1 | Disposable lighter | A normal soft-flame one |
| — | Breadboard, wires, sparklers | Use **thick** wires for the arc module's power |

---

## The no-fire version

Same button, countdown, lights, song and bears, with no gas, no high voltage and no flame.

**Leave out:** the arc module, the IRLZ44N with its 220 Ω and 10 kΩ resistors, one 1N5819, the ARM switch, the servo, the 470 µF capacitor, the lighter and the sparklers. Leave pins **P26** and **P18** empty.

**You still need:** the ESP32, the screen, the button, the three RGB LEDs with their nine 220 Ω resistors, and the buzzer with its 2N2222, 220 Ω resistor and diode.

- **Power:** a normal USB cable is enough. Take the buzzer's 5 V from the ESP32's **5V** pin.
- **Code:** use the same sketch or `.bin` files. In the sketch, set `ARC_ENABLED = false` so the arc pin always stays off. The READY screen then says "REHEARSAL - no arc".
- The countdown picture still pauses for 1.5 s with 4 s left, where the arc would fire. That's normal.

You can add the servo, arc and lighter later without changing the rest.

<p align="center"><a href="kicad/no-fire/sparkler-no-fire-schematic.pdf"><img src="kicad/no-fire/sparkler-no-fire-schematic.png" width="900" alt="No-fire schematic: ESP32, screen, button, buzzer and three RGB LEDs"></a></p>

This schematic fits every no-fire build, including the New Year's and troll versions. It's the full one without the fire parts, so the pins are the same. Three parts have new numbers: the buzzer's resistor is R10, its transistor is Q1 and its diode is D4.

---

## Wiring

This is the full build. Not using fire? Use [the no-fire schematic](#the-no-fire-version) instead.

<p align="center"><a href="kicad/birthday-sparkler-schematic.pdf"><img src="kicad/birthday-sparkler-schematic.png" width="900" alt="Full schematic"></a></p>

### ESP32 pins

| ESP32 pin | Goes to |
| --- | --- |
| P27 | Red button, other side to GND |
| P26 | 220 Ω → IRLZ44N gate. Also 10 kΩ from P26 to GND |
| P18 | Servo signal (orange) |
| P19 | 220 Ω → 2N2222 base |
| P21 / P22 | OLED SDA / SCL |
| 3V3 | OLED VCC |
| P32, P33, P25 | LED 1: red, green, blue, each through 220 Ω |
| P14, P13, P23 | LED 2: red, green, blue, each through 220 Ω |
| P17, P16, P4 | LED 3: red, green, blue, each through 220 Ω |
| 5V and GND | 5 V supply |

### Arc module

```
Supply + ───── ARM switch ───── arc module + (red)
arc module − (green) ────────── IRLZ44N drain  (middle leg)
IRLZ44N source (right leg) ──── GND
P26 ──[ 220 Ω ]──────────────── IRLZ44N gate   (left leg)

1N5819 across the module: stripe to +, other end to −
```

The IRLZ44N's legs are given with the text facing you and the legs pointing down.

> [!IMPORTANT]
> **Run the arc module's + wire straight to the power supply, not through the breadboard.** Every wire and breadboard contact loses some voltage, and the more current you pull, the more it loses. The arc pulls so much that the ESP32 restarts if they share the same wires. That one wire fixed this build.

Keep the arc module and its high-voltage wires **20 to 30 cm** away from the ESP32 and the screen.

### Buzzer

```
Supply 5 V ──┬── buzzer +
             └── diode, stripe end
buzzer −  ───┬── diode, other end
             └── 2N2222 collector
P19 ──[ 220 Ω ]── 2N2222 base (middle leg)
GND ───────────── 2N2222 emitter
```

The base is the middle leg on the plastic 2N2222, but the **outer two legs swap between makers**. Look up the exact text printed on yours.

### Servo

Red to 5 V, brown to GND, orange to P18. Put the 470 µF capacitor across the servo's red and brown, with its **striped leg on brown**.

---

## Put the code on the ESP32

> [!WARNING]
> Before you plug in USB: **ARM off, and the power supply's + wire disconnected.** Never connect both at once, and never run the arc from a computer's USB port.

### Option 1: from the browser, nothing to install

Good for a first try. The servo angles are fixed in these files, so you'll probably want Option 2 later.

1. Download a file from [`firmware/`](firmware/): `birthday.bin`, `we_wish_you.bin`, `jingle_bells.bin`, `new_year_50.bin` or `troll.bin`.
2. Open <https://espressif.github.io/esptool-js/> in Chrome or Edge.
3. Under **Program**, set the baud rate to **115200**, click **Connect** and pick your board's port.
4. Change the flash address from `0x1000` to **`0x0`**. The board won't start if you skip this.
5. Choose the file and click **Program**.
6. When it's done, press **EN** on the board. The screen shows **READY**.

### Option 2: Arduino IDE

1. In **Boards Manager**, install **esp32 by Espressif Systems**, version 3.x (made with 3.3.11).
2. In **Library Manager**, install **Adafruit SSD1306** and accept the other libraries it asks for.
3. Open `birthday_sparkler/birthday_sparkler.ino`, `new_year/new_year.ino` for New Year's, or `troll/troll.ino` for the troll version.
4. Choose the board **ESP32 Dev Module** and your port, then press **Upload**.

No port in the list? Your cable may be charge-only, or you need the USB driver for your board (usually CP210x or CH340).

---

## Build and test, step by step

Do these in order. Each step proves one thing, so if something fails, you know where to look.

1. **Wire everything except the arc module and the lighter.** Flash the code. The screen should show READY.
2. **Run the countdown once.** Check the servo, the beeps, the three LEDs, the song and the bears.
3. **Find your servo angles.** Keep the lighter away from the servo. Open the Serial Monitor at 115200 baud, set to send a newline. On the READY screen, type an angle such as `120` and press Enter. The servo goes there for 4 s and comes back.
4. **Set the angles in the sketch,** then upload again:
   ```cpp
   const int SERVO_REST_DEG  = 90;   // not touching the lighter
   const int SERVO_PRESS_DEG = 180;  // lighter fully pressed
   ```
5. **Mount the lighter and the servo** so neither can move. The arm should press the lever all the way down without straining.
6. **Test the gas, ARM off.** Run the countdown and listen for a clear hiss at 7 s left. Press the button to stop, then air the area out.
7. **Test the arc, no gas.** Move the lighter away, connect the arc module and turn ARM on. The arc should jump between the two tips at 4 s left, and the countdown should finish without a restart.
8. **Turn the supply off, put the lighter and tips in place,** and try the flame without sparklers.
9. **Add the sparklers last.** Turn ARM on just before you press the button, and stand back.

---

## Getting the gas to light

If you can hear gas and see the arc but there's no flame, the arc is almost always in the wrong place. Butane only burns when it's mixed with the right amount of air. There's too much gas right at the nozzle, and too little a few millimetres outside the stream.

- **Start with the tips 3 to 5 mm apart and 3 to 5 mm above the nozzle,** so the arc crosses the edge of the gas stream. If that doesn't catch, try about 8 mm, then 10 mm.
- **Watch where the arc jumps.** It takes the easiest path, so it may prefer the lighter's metal hood or wheel. Keep the tips closer to each other than to any other metal.
- **Taking the metal hood off can help.** Do it with the lighter cool and glasses on, and hold the wheel down, because the spring and flint can shoot out. Leave the lever, nozzle and valve alone. If the lighter hisses by itself afterwards, don't use it.
- **Keep the air still during the run.** A fan or draught blows the gas away. Air the place out again after each try.
- **A weak hiss** means the lever isn't fully down.

---

## Troubleshooting

After an unwanted restart, small text at the top of the READY screen tells you what happened and when, for example `POWER DIP 3.9s left`.

| Problem | Likely cause |
| --- | --- |
| `POWER DIP` around 7 s left | The servo pulls the 5 V down. Use thicker wires, or give the servo its own two wires to the supply |
| `POWER DIP` around 4 s left | The arc pulls the 5 V down. Run its + wire straight to the supply, and check that the current limit is at least 3 A |
| `HUNG` around 4 to 2.5 s left | Arc noise. Move the arc module and its wires further from the ESP32 and the screen |
| `CRASH` | A bug or noise. Run it with ARM off to find out which |
| Restarts, but no text | Power was lost completely, or something triggered the EN pin |
| No sound | Check the 2N2222's outer legs, that its emitter goes to GND and not 5 V, and that the diode's stripe is on 5 V |
| Quiet or no melody | It may be an active buzzer. Use a passive one |
| LED colours are wrong | The leg order varies. Swap that LED's wires |
| LEDs glow the opposite way | They're common anode. Wire the long leg to 3V3 and set `RGB_COMMON_ANODE = true` |
| Blank screen | Swap SDA and SCL, and check that VCC goes to 3V3 |
| Board won't start after flashing the `.bin` | The address wasn't `0x0`. Flash it again |

---

## Make it yours

Everything you'd normally change is at the top of the sketch.

- **Pick the version:** `#define VERSION 1`
  - `1` Happy Birthday
  - `2` We Wish You a Merry Christmas, with a Santa hat, snow and "Happy Holidays"
  - `3` Jingle Bells, with the same holiday animation
- **Rehearse without the arc:** set `ARC_ENABLED = false`. The screen says REHEARSAL.
- **Timing:** `GAS_BEFORE_ARC_MS`, `ARC_MS` and `FLAME_MS`. The show always starts at zero. The code won't compile if you ask for too much unlit gas.
- **Animations:** edit `tools/make_hug_frames.py` and run it (needs Python with Pillow and NumPy, and a cursive font: it uses Script MT Bold from Windows).

<p align="center"><img src="images/xmas_preview.gif" width="400" alt="Holiday version: Santa hat, snow and Happy Holidays"></p>

---

## Credits

Designed by **[@diaawastaken](https://www.instagram.com/diaawastaken/)** on Instagram. If you build one, share it and tag me for a shoutout! 🎂

**Making content with this?** Videos, posts or tutorials: tag [@diaawastaken](https://www.instagram.com/diaawastaken/).

---

## License

| Part | License | File |
| --- | --- | --- |
| Code ([`birthday_sparkler/`](birthday_sparkler/), [`new_year/`](new_year/), [`troll/`](troll/), [`firmware/`](firmware/), [`tools/`](tools/)) | [MIT](https://opensource.org/license/mit) | [`LICENSE-FIRMWARE`](LICENSE-FIRMWARE) |
| Hardware design ([`kicad/`](kicad/)) | [CERN-OHL-P v2](https://ohwr.org/cern_ohl_p_v2.txt) | [`LICENSE-HARDWARE`](LICENSE-HARDWARE) |
| Docs and images (this README, [`images/`](images/)) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [`LICENSE-DOCS`](LICENSE-DOCS) |

**In short:** you're free to build it, change it and share it, as long as you keep the credit to **@diaawastaken**. The `.bin` files also contain the ESP32 Arduino core and the Adafruit GFX, SSD1306 and BusIO libraries, which keep their own licenses.
