#!/bin/bash
# @raycast.schemaVersion 1
# @raycast.title Steam GyroLab
# @raycast.mode silent
# @raycast.icon 🎮
# @raycast.packageName GyroLab
# @raycast.description Launch Windows Steam with Bluetooth gyro support in CrossOver.
set -eu
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
exec ./gyrolab steam
