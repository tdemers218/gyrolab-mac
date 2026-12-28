# GyroLab for Mac

Use Bluetooth gyro aiming in Windows Steam through CrossOver on macOS. GyroLab builds a small Wine device manager change locally and applies it to a **separate copy** of your Steam bottle. Steam Input handles the aiming.

**Experimental.** One confirmed setup so far. An 8BitDo Ultimate 2C Bluetooth (Switch model) aimed in SUPERHOT with USB disconnected. Steam briefly disconnected and reopened the controller during startup. Long sessions, repeated reconnects, sleep, rumble and other controllers still need testing.

| Component | Tested configuration |
| --- | --- |
| Mac | Apple M4, macOS 26.6.2 |
| CrossOver | 26.3.0 build 26.3.0.39832, x86-64 Windows module |
| Bluetooth | 057E:2009, usage page 1, usage 5 |
| Game | SUPERHOT, Steam Input Gyro to Mouse |

Other controllers can share this ID. A matching ID alone doesn't confirm motion support. Pro 3, other Switch controllers, Linux and other CrossOver builds are untested. This does not affect GeForce NOW or native Steam for Mac.

![Example dashboard with a Bluetooth controller](dashboard.gif)

## Launch Steam from Raycast, Spotlight or a shell

After setup, run `./install-launchers.sh` from the checkout to install **Steam GyroLab.app** in ~/Applications and link `gyrolab` in ~/.local/bin. Use `./install-launchers.sh --sikarugir` for both shortcuts. Keep the checkout for CLI use. Reinstall the shortcuts after updating the checkout. The apps are compiled locally with Swift and ad-hoc signed. On first launch macOS may ask for access to a removable volume.

Search for **Steam GyroLab** in your launcher or run one of these commands. With other Steam sessions closed, the first two open the CrossOver copy directly. The third selects the experimental Sikarugir copy.

```sh
gyrolab steam
open -a "Steam GyroLab"
gyrolab steam --sikarugir
```

If ~/.local/bin is outside PATH, use `"$HOME/.local/bin/gyrolab" steam`. Add `--dry-run` to check the selected setup without launching. For Raycast Script Commands, add the [raycast](raycast) directory under Extensions → Script Commands. The app shortcuts also work independently of those scripts. The dashboard command remains `gyrolab`.

## Sikarugir (experimental)

The Wine 10 profile uses a separate source build. It accepts a Steam wrapper only when the engine identifies itself as Sikarugir 10.0 revision 2 and the cfgmgr32, setupapi and WineBus hashes match. Keep the 2C connected over Bluetooth before launch. Exit other Steam sessions and the source wrapper first. Use the build prerequisites below.

```sh
./gyrolab wrappers
./gyrolab build --sikarugir
./gyrolab setup --sikarugir
./gyrolab steam --sikarugir
```

Use `--wrapper "/path/to/Steam.app"` instead of `--sikarugir` for an explicit path. Discovery checks common application folders and Sikarugir folders on mounted volumes. Only choose wrappers you trust. The tool creates a private **GyroLab-Steam** prefix beside the wrapper and keeps using that wrapper’s Wine runner and Frameworks. It requires the observed stock DisableHidraw=1 policy and a relative C: drive mapping. Setup takes a full copy and leaves the original untouched. One copy is supported per directory. The copied prefix may include account data, cloud saves and links to shared game files. Do not share it.

After closing the test apps, run `./gyrolab restore --sikarugir` to restore the DLL and registry in the copy. The copy stays on disk. Never mix runners on one prefix. Recheck after wrapper updates. The direct Wine launch does not reproduce every wrapper option, renderer or custom startup command.

**Test status.** The Wine 10 prototype initially returned error 52 for the device interface. With the profile active, interface, node and parent lookups succeeded. Two versions of Steam’s SDL3 library detected accelerometer and gyro and each completed 1,000 stationary gyro reads. Steam loaded the module and matched the Bluetooth parent. Full Steam Input calibration and gameplay on Sikarugir remain unverified. Steam’s graphics query helper also reported a missing SDL2.dll in the test copy. CrossOver remains the only profile with confirmed in-game aiming.

The [Wine 10 patch](sikarugir.patch) uses the [Wine 10.0 tag in Sikarugir’s repository](https://github.com/Sikarugir-App/wine/tree/b073859675060c9211fcbccfd90e4e87520dc2c2) as a compatibility build. Its unmodified cfgmgr32 export names, ordinals and forwarded functions matched the installed module. The vendor’s exact downstream build provenance was unavailable. The stock Wine runner is unchanged. The patch implements the missing HID interface listing via SetupAPI and resolves one real HID/WINEBUS pair based on the Bluetooth location reported by macOS. A change of location requires restarting this Steam session.

## Navigate with a controller

Connect a single Bluetooth Switch controller (057E:2009) and open `gyrolab`. Release the buttons and center the left stick to activate navigation. Use the printed Switch labels, independent of your Steam layout. Press **−** on the dashboard for a guide.

| Screen | Controller shortcuts |
| --- | --- |
| Dashboard | Left stick or D-pad to move, L/R to change profile, bottom B to select, right A to go back or quit |
| Shortcuts | X opens Motion Lab, Y cycles models, + opens CrossOver Steam layout settings, L3 rescans, R3 pauses animation |
| Setup | B accepts the default Steam bottle. Type custom names on the keyboard. Press + to confirm a reviewed action or A to cancel |
| Motion Lab | + starts training, − returns, Y cycles inputs, X opens tuning, R centers, L clears peaks, R3 freezes the model |
| Lab D-pad | Up cycles difficulty, down switches aim and axes, left toggles auto-center, right cycles models |
| Tuning | Up/down selects a setting, left/right adjusts it, B closes |
| Training | Both sticks and ZR stay dedicated to practice. R centers and + or − stops the round |

The menu uses a temporary non-exclusive HID reader. It may request full reports on Blue without enabling the gyro. It closes on terminal focus loss (where supported), during dashboard jobs and when Risk of Rain 2 is detected. Keyboard and mouse remain usable if the controller disconnects. Close the dashboard before playing in terminals without focus reporting.

## Test gyro and buttons

Run `gyrolab test` or press **G** in the dashboard. Connect one Ultimate 2C Bluetooth Switch controller. Move either stick or click it to light up its cap. The two-tone Ultimate 2C model has a blue home ring and separate front bumpers (L/R) and rear triggers (ZL/ZR). Its status lights are decorative. Each turns yellow when pressed. Tilt the pad to rotate the model. Hold the controller in your normal playing position when starting. Gravity corrects tilt drift. The preview checks the last 0.75 seconds of motion for a steady grip, tolerates small hand tremors and eases back to center at the new resting tilt. **A** toggles auto-centering for this session. **C** sets a new neutral pose, **R** clears peaks, **P** toggles model movement and **Q** exits the preview. Heading can still drift because gravity cannot measure horizontal turns. Large angles are limited on screen.

### Aim and practice

Press **M** or click the model name to cycle Ultimate 2C, Pro 3 and SN30 Pro. The selection changes the artwork for this session. It does not switch drivers or establish hardware compatibility.

| Key | Action |
| --- | --- |
| I | Cycle gyro, right stick, left stick, gyro + right or gyro + left |
| S | Tune gyro gain, stick speed, response exponent and outer stick acceleration |
| + / − | Adjust gyro gain, or stick speed in stick-only mode |
| C | Zero the turn measurements and recenter the reticle and model |
| T | Switch between the crosshair and raw gyro axes |
| D | Cycle Easy (large rings), Normal (medium rings), and Hard (small moving rings) before starting |
| B | Start or stop a 30-second round. Aim inside each pink ring and press ZR once per shot |

In training, move with the left stick and aim with the right stick plus gyro. Movement shifts the range opposite your steps. Select Right with **I** for stick-only aim. Left and Gyro+L reverse the sticks. Gyro preview automatically adds the right stick during rounds.

Scores are saved per difficulty and training input mode in `~/Library/Application Support/GyroLab/scores.json`. Switching away pauses the round and closes the reader in terminals supporting focus reports. The CLI does not move your mouse or edit Steam.

The simulation integrates degrees using report timestamps. The reticle stops at ±28° horizontally and ±18° vertically. **S** shows the full, unclipped rotation. Resizing changes drawing scale only. Stick speed is in degrees per second. An exponent above 1 softens the center. Boost ramps up over one second above 90% deflection. The model can auto-center without moving your aim.

### Match a favorite sensitivity

For Steam Input gyro-to-joystick, keep your current mapping. In the reference game, measure how far the camera turns when you turn your controller 90° at a comfortable speed. Repeat in the destination game. For example, a favorite turn of 180° and a measured turn of 120° at setting 2 suggest trying setting 3.

```sh
gyrolab match ror2 --setting 2 --physical 90 --observed 120 --target 180
gyrolab match stick --setting 4 --seconds 1 --observed 135 --target 180
gyrolab match manual --setting 2 --observed 120 --target 180 --fov 100 85
```

Use `steam` to estimate a Steam sensitivity control, `ror2` for Risk of Rain 2, or `manual` for other games. These use the same measured ratio. Adjust only one sensitivity at a time. For sticks, measure at full deflection for the same time in both games. Recheck short and long turns separately. Acceleration, dead zones, curves, turn limits and aim assist can prevent an exact match. Try the reported gyro scale or average stick speed in **S**.

For matched angular rotation, omit `--fov`. To approximate the same small movement near screen center instead, supply both effective horizontal FOVs including any zoom. For measured matches use the actual observed turn while scoped.

For linear mouse input with default yaw, `source` and `quake3` use 0.022 degrees per count at sensitivity 1, based on the [Valve Source SDK](https://github.com/ValveSoftware/source-sdk-2013/blob/master/src/game/client/in_mouse.cpp) and [Quake III source](https://github.com/id-Software/Quake-III-Arena/blob/master/code/client/cl_main.c). Use the measured method if a game overrides this scale. With mouse acceleration off, pass the actual mouse counts sent in a test turn. For example, 5,000 counts for a 180° turn corresponds to 10,000 dots per 360°. Use `--zoom` only for a known linear sensitivity multiplier.

```sh
gyrolab match source --setting 1 --counts 5000 --target 180
gyrolab match quake3 --setting 2 --counts 5000 --target 90 --zoom 0.5
```

This macOS preview uses Xcode Command Line Tools to compile a temporary IOKit reader. It reads full Bluetooth reports for 057E:2009, usage 1/5. If needed it requests motion and full reports on the tested “Blue” device. Other names require an existing full motion stream. The mode may persist until reconnect. No remapping, Steam layout edits or input recording. This test checks the Mac connection. Confirm Steam Input separately in a game.

## Open the dashboard

Run `./gyrolab` in Terminal. Resize the window while it runs. Wide terminals show the controller alongside the selected action, and smaller windows stack them. The home screen runs a demo animation. Press **G** for a live preview.

- In terminals with mouse reporting enabled, click a sidebar row to select it or scroll to move the selection. Click the Enter bar to run it. Click the controller to open Motion Lab. Profile tabs, footer shortcuts and dialog buttons are clickable too.
- Use ↑ ↓ or 1–6 to select an action and Enter to run it. Build, setup and restore ask for confirmation.
- Use Tab or ← → to switch between CrossOver and experimental Sikarugir.
- Devices refresh every three seconds. Press R to rescan the installation too. Choose **Controllers** to inspect HID identifiers.
- Press P to pause or resume the model, ? for help and Q to quit.

The dashboard needs at least 52 columns and 16 rows. It checks macOS Reduce Motion on startup. Use `GYROLAB_REDUCE_MOTION=1 ./gyrolab` for a still model or `NO_COLOR=1 ./gyrolab` for plain text. The commands below also work independently.

## Check a controller

With Python 3.9+ and Git installed, connect one controller and run the following in Terminal. The diagnostic prints only OS, architecture, CrossOver version, vendor/product IDs, transport and usage. It needs no build or Steam login.

```sh
git clone https://github.com/tdemers218/gyrolab-mac.git
cd gyrolab-mac
./gyrolab doctor
./gyrolab
```

[Report your controller](https://github.com/tdemers218/gyrolab-mac/issues/new?template=controller.yml) even if it's unsupported. Include the exact model, mode and firmware if known.

## Try the fix

Use a checkout path without spaces. You need Xcode Command Line Tools, Homebrew GNU Bison 3.8.2 and space for a full bottle copy plus a Wine build. The build downloads pinned [CodeWeavers source](https://www.codeweavers.com/crossover/source) and [LLVM-MinGW](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215), checks their SHA-256 hashes, builds the original and patched modules and compares exports. Review the [patch](gyro-bluetooth.patch) and [build script](build.sh) before running.

```sh
brew install bison
export PATH="$(brew --prefix bison)/bin:$PATH"
./gyrolab build
```

Exit native and Windows Steam and quit apps in the source bottle. Unplug USB, connect the 2C via Bluetooth and confirm that doctor lists a candidate. Replace Steam below if your bottle has a different name.

```sh
./gyrolab setup "Steam"
./gyrolab launch
```

**Switch or Xbox buttons** — Press **L** or click **Steam layout** on the CrossOver dashboard to open Windows Steam → Settings → Controller. Select the controller and turn **Use Nintendo Button Layout** off for Xbox positions (A bottom, B right, X left, Y top). Turn it on for Switch positions. Steam saves the choice for that controller across games. Custom game bindings can still override it. GyroLab leaves gyro settings and game files alone.

Setup creates **GyroLab-CLI** once. It refuses to reuse a bottle, change an existing raw HID policy, or patch a different engine hash. For subsequent sessions, exit other Steam instances and run **`./gyrolab launch`**. The ordinary CrossOver shortcut may load stock Wine. To override discovery set `GYROLAB_APP` to the CrossOver.app path and `GYROLAB_BOTTLES` to the folder containing your bottles.

In Windows Steam, check Settings → Controller → Calibration & Advanced Settings. Try a single-player game with Gyro to Mouse enabled in its controller layout. Test stationary drift, fine aiming and reconnects. Keep this experimental DLL away from anti-cheat games. The copy includes Steam account data and can share external libraries and cloud settings. Never publish a bottle or its logs.

The original pilot build in a bottle named GyroLab is recognized for launch only when its module and backup hashes match and no GyroLab-CLI exists. Use the pilot’s own rollback script for that installation.

## Undo

Quit all apps in GyroLab-CLI, then run `./gyrolab restore`. It verifies the DLL and registry snapshot, restores both and retains the copy. The original bottle and CrossOver app are never patched. If setup was interrupted, an update changed files or a check fails, stop using the copy. Keep any saves you need before removing just GyroLab-CLI through CrossOver. Never delete shared game library folders.

## Why this works

1. Stock WineBus selected a synthetic SDL controller with 15 input bytes. The test bottle sets EnableHidraw for 057E:2009 and DisableHidraw to zero. This exposed the original 49-byte Bluetooth reports padded by Windows.
2. Steam's SDL still tried USB setup. Wine's CM_Get_Parent returned error 13. [SDL checks the parent for the Bluetooth transport](https://github.com/libsdl-org/SDL/blob/main/src/hidapi/windows/hid.c), which affects [Switch initialization](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_switch.c).
3. The 64-bit cfgmgr32 patch resolves an existing Bluetooth node with the same instance suffix and augments its compatible IDs in memory only for the observed Wine ID list. Other queries use Wine's existing behavior. The launcher selects this module for the session, including child processes.

The patched Windows SDL test saw a gyro and accelerometer. During gameplay, a passive sample measured 753 Bluetooth reports in 15 seconds. This measures report cadence, not latency.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md). This is an independent community experiment developed with AI assistance. The source is licensed under [LGPL-2.1-or-later](LICENSE). Wine retains its original copyrights and license. No CrossOver or Steam binaries are distributed.
