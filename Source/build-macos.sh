#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -m) != arm64 || $(uname -s) != Darwin ]]; then
    echo "Для сборки нужен Mac с Apple Silicon и терминал arm64." >&2
    exit 1
fi

python3.13 -m venv .venv
python=.venv/bin/python
"$python" -m pip install -r Source/requirements.txt

mkdir -p build dist
work=$(mktemp -d "$PWD/build/mac.XXXXXX")
out="$PWD/dist"
if [[ -e "$out/Кавалок.app" || -e "$out/Кавалок" ]]; then
    out=$(mktemp -d "$out/mac.XXXXXX")
fi

# Use the game's own door icon for Finder and the Dock.
export SDL_AUDIODRIVER=dummy LOCALAPPDATA="$work/profile"
PYTHONPATH=Source "$python" - "$work" <<'PY'
import sys
from pathlib import Path
from game import icon, pg
icons = Path(sys.argv[1]) / 'door.iconset'
icons.mkdir()
door = icon()
for size in (16, 32, 128, 256, 512):
    for scale in (1, 2):
        side = size * scale
        image = pg.transform.scale(door, (side, side))
        suffix = '@2x' if scale == 2 else ''
        pg.image.save(image, icons / f'icon_{size}x{size}{suffix}.png')
PY
iconutil -c icns "$work/door.iconset"
"$python" -m PyInstaller --windowed --onedir --noupx --target-arch arm64 \
    --name Кавалок --osx-bundle-identifier com.stepikccc-creator.kavalok \
    --icon "$work/door.icns" --exclude-module numpy \
    --specpath "$work" --workpath "$work" --distpath "$out" \
    --add-data "$PWD/Source/art:art" --add-data "$PWD/Source/sound:sound" \
    "$PWD/Source/game.py"

app="$out/Кавалок.app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/Кавалок" --check
"$app/Contents/MacOS/Кавалок" --preview-six --check
echo "Проверки прошли. $app"
