#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p "$HOME/.local/bin" "$HOME/Applications"
cli="$HOME/.local/bin/gyrolab"
if [ -e "$cli" ] || [ -L "$cli" ]; then
    test "$cli" -ef "$PWD/gyrolab" || { echo "Existing command belongs to another installation"; exit 1; }
else
    ln -s "$PWD/gyrolab" "$cli"
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
swiftc -O Launcher.swift -o "$tmp/Launcher"
install_app() {
    app="$HOME/Applications/$1.app"
    if [ -e "$app" ]; then
        test "$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist")" = "io.github.tdemers218.gyrolab.$2" || exit 1
    fi
    mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
    cp gyrolab sikarugir.py "$app/Contents/Resources/"
    cp "$tmp/Launcher" "$app/Contents/MacOS/Launcher"
    cat >"$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>io.github.tdemers218.gyrolab.$2</string>
<key>CFBundleExecutable</key><string>Launcher</string>
<key>CFBundleName</key><string>$1</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSUIElement</key><true/>
</dict></plist>
PLIST
    codesign -s - --force "$app"
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$app"
    echo "Installed $app"
}
install_app 'Steam GyroLab' crossover
if [ "${1:-}" = "--sikarugir" ]; then
    install_app 'Steam GyroLab Sikarugir' sikarugir
fi
