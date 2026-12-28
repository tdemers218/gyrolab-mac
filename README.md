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

![Example dashboard with a Bluetooth controller](dashboard.svg)

## Open the dashboard

Run `./gyrolab` in Terminal. Use ↑ and ↓ or 1–6 to select an action, Enter to run it, R to refresh and Q to quit. The dashboard reads local state on entry and refresh. Choose **Controllers** to get text for an issue. Set `NO_COLOR=1` for a plain display. The commands below work without the dashboard.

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
