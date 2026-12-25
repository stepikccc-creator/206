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
target="$PWD/dist/Кавалок.app"
for installed in "/Applications/Кавалок.app" "$HOME/Applications/Кавалок.app"; do
    if [[ -d "$installed" ]]; then
        target="$installed"
        break
    fi
done

# Keep PyInstaller's extra executable and the test bundle out of Spotlight.
work=$(mktemp -d "$PWD/build/.mac.XXXXXX")
out="$work/out"
app="$out/Кавалок.app"
lsregister=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
cleanup_build() {
    rm -rf -- "$work"
    # Running --check can register even a hidden bundle. Drop it after removal.
    if [[ -x "$lsregister" ]]; then
        "$lsregister" -u "$app" 2>/dev/null || true
    fi
}
trap cleanup_build EXIT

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

codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/Кавалок" --check
"$app/Contents/MacOS/Кавалок" --preview-six --check
# Only replace this game's bundle, and only after both checks have passed.
if pgrep -x Кавалок >/dev/null; then
    echo "Закрой Кавалок перед обновлением. Прежняя версия сохранена." >&2
    exit 1
fi
"$python" - "$app" "$target" <<'PYCODE'
import ctypes, os, plistlib, sys
from pathlib import Path

app, target = map(Path, sys.argv[1:])
if target.is_symlink():
    sys.exit(f"Не заменяю ссылку {target}")
if target.exists():
    with (target/'Contents/Info.plist').open('rb') as info:
        if plistlib.load(info).get('CFBundleIdentifier') != 'com.stepikccc-creator.kavalok':
            sys.exit(f"В {target} находится другое приложение")
    # An atomic exchange leaves the previous build in the temporary directory.
    libc = ctypes.CDLL(None, use_errno=True)
    RENAME_SWAP = 2
    if libc.renamex_np(os.fsencode(app), os.fsencode(target), RENAME_SWAP):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(target))
else:
    app.rename(target)
PYCODE
if [[ -x "$lsregister" ]]; then
    # An exchange changes the file ID at the same path.
    "$lsregister" -u "$target" 2>/dev/null || true
    "$lsregister" -f "$target" || true
fi
echo "Проверки прошли. $target"
