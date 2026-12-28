# Help test a controller

Start with one controller connected. Run `./gyrolab doctor` in each mode and open a controller report. Reports of failures are useful. Please omit serial numbers, Bluetooth addresses, account names, registry exports, game libraries and raw logs.

For code changes, explain the failing layer and include a small test. Keep the original bottle, vendor app and unrelated controllers unchanged. Match the real transport and device identity. Never enable a whole vendor by default. Test USB separately from Bluetooth and report whether motion, buttons, sticks, triggers, rumble and reconnects work. Use offline games only.

Run `python3 -m unittest discover -s tests`. Keep patches here. Do not submit AI-generated code from this project to WineHQ.
