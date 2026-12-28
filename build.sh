#!/bin/bash
set -eu
cd "$(dirname "$0")"
out="$PWD"
stock="$1"
mkdir -p .cache
cd .cache
fetch() {
    if [ ! -f "$1" ]; then
        curl -fLsS --retry 2 "$2" -o "$1.part"
        mv "$1.part" "$1"
    fi
    echo "$3  $1" | shasum -a 256 -c -
}
fetch cx.tar.gz https://media.codeweavers.com/pub/crossover/source/crossover-sources-26.3.0.tar.gz ac99c8ca4b3848f3e81784135f023df266b61c2345726ea55a50b3e030dd6872
tool=llvm-mingw-20261215-ucrt-macos-universal
fetch llvm.tar.xz "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/$tool.tar.xz" b4351e7d29b9b0a706802a29e9006b0c617e06608d8d781d521d463c783bf46c
test -d "$tool/bin" || tar xf llvm.tar.xz
export PATH="$PWD/$tool/bin:$PATH"
if command -v brew >/dev/null && [ -x "$(brew --prefix bison)/bin/bison" ]; then
    export PATH="$(brew --prefix bison)/bin:$PATH"
fi
bison --version | grep -q '3.8.2' || { echo 'Put GNU Bison 3.8.2 on PATH first.'; exit 1; }
base=$(mktemp -d "$PWD/rebuild.XXXXXX")
tar -C "$base" -xzf cx.tar.gz sources/wine
cd "$base"
mkdir build
cd build
../sources/wine/configure --enable-archs=x86_64 --disable-tests --without-x --without-freetype
dll=dlls/cfgmgr32/x86_64-windows/cfgmgr32.dll
exports(){ llvm-readobj --coff-exports "$1" | grep -E 'Name:|Ordinal:'; }
make -j6 "$dll"
cp "$dll" ../original-build.dll
diff <(exports "$stock") <(exports "$dll")
(cd ../sources/wine && patch -p1 < "$out/gyro-bluetooth.patch")
touch ../sources/wine/dlls/cfgmgr32/{main.c,cfgmgr32.spec}
python3 - <<'PY'
from pathlib import Path
p=Path("Makefile")
s=p.read_text()
start=s.index("\ndlls/cfgmgr32/x86_64-windows/cfgmgr32.dll:")
end=s.index("\n",s.index("\n\ttools/winegcc/winegcc ",start)+1)
block=s[start:end]
assert block.count("-Wl,--wine-builtin ")==1
p.write_text(s[:start]+block.replace("-Wl,--wine-builtin ","")+s[end:])
PY
rm -f "$dll" dlls/cfgmgr32/x86_64-windows/main.o
make -j6 "$dll"
diff <(exports "$stock") <(exports "$dll")
strings "$dll" | grep "GyroLab matched Bluetooth parent"
echo "$PWD/$dll"
shasum -a 256 "$dll"
cp "$dll" "$out/.cache/cfgmgr32.dll"
cd "$out/.cache"
shasum -a 256 cfgmgr32.dll > build.sha256
