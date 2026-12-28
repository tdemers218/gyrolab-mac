#!/bin/bash
# @raycast.schemaVersion 1
# @raycast.title Steam GyroLab Sikarugir
# @raycast.mode silent
# @raycast.icon 🎮
# @raycast.packageName GyroLab
# @raycast.description Launch Windows Steam with Bluetooth gyro support in Sikarugir.
set -eu
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
exec ./gyrolab steam --sikarugir
