#!/bin/sh
# Assemble le bundle .app (fonctionne aussi sous Linux).
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Dest : 1er argument, sinon à côté du dépôt
DEST="${1:-$ROOT/../IA privée BF Alliance.app}"
APP="$DEST"
CONTENTS="$APP/Contents"

rm -rf "$APP"
mkdir -p "$CONTENTS/MacOS" "$CONTENTS/Resources"

cp "$ROOT/macos/Info.plist" "$CONTENTS/Info.plist"
cp "$ROOT/macos/bf-alliance-chat" "$CONTENTS/MacOS/bf-alliance-chat"
chmod 755 "$CONTENTS/MacOS/bf-alliance-chat"
cp "$ROOT/macos/AppIcon.icns" "$CONTENTS/Resources/AppIcon.icns"

# Fichiers de l'interface et le serveur, dans Resources
for f in index.html app.js style.css favicon.svg server.py; do
  cp "$ROOT/$f" "$CONTENTS/Resources/$f"
done
chmod 755 "$CONTENTS/Resources/server.py"
# Lecteur PDF local (pdf.js), sans CDN
if [ -d "$ROOT/vendor" ]; then
  rm -rf "$CONTENTS/Resources/vendor"
  cp -R "$ROOT/vendor" "$CONTENTS/Resources/vendor"
fi

# Marqueurs typiques d'un bundle macOS
touch "$APP/Contents/PkgInfo" 2>/dev/null || true
printf 'APPL????' > "$CONTENTS/PkgInfo"

echo "Bundle créé : $APP"
