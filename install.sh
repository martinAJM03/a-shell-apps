#!/bin/sh
# a-Shell Test App installer, modeled on BariStore's docs/install.sh:
#   curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh
# Puts the package in Documents/.ashell-test/app/ashelltest and the
# `ashell-test` command in Documents/bin. Run it again to update.
#
# a-Shell's `sh` without -c is dash. No cd, no exit, no python3 -c (ios_system
# joins and splits a command's arguments again).

if [ "$TERM_PROGRAM" != "a-Shell" ]; then
  echo "The a-Shell Test App runs in a-Shell or a-Shell mini."
  echo "Open one of them and run this line there:"
  echo "  curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh"
else
  DOCS="$HOME/Documents"
  TARBALL="${ASHELL_TEST_TARBALL:-https://codeload.github.com/martinAJM03/a-shell-apps/tar.gz/refs/heads/main}"
  APP="$DOCS/.ashell-test/app"
  WORK="$DOCS/.ashell-test/install"
  CMD="$DOCS/bin/ashell-test"

  ok=1
  rm -rf "$WORK"
  if ! mkdir -p "$WORK" "$DOCS/bin" 2>/dev/null; then
    echo "Cannot write in $DOCS."
    ok=0
  fi
  if [ "$ok" = 1 ]; then
    echo "Downloading the a-Shell Test App..."
    curl -fsSL -o "$WORK/test-app.tar.gz" "$TARBALL" || { echo "The download failed: check the connection and run the line again."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    tar -xzf "$WORK/test-app.tar.gz" -C "$WORK" || { echo "The download is damaged: run the line again."; ok=0; }
  fi
  SRC=""
  if [ "$ok" = 1 ]; then
    for d in "$WORK"/*/ashelltest; do
      [ -f "$d/__init__.py" ] && [ -f "$d/command.py" ] && SRC="$d"
    done
    [ -n "$SRC" ] || { echo "The download holds no a-Shell Test App."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    python3 "$SRC/validate.py" || { echo "The download is incomplete."; ok=0; }
  fi

  if [ "$ok" = 1 ]; then
    if [ ! -d "$APP" ] && [ -d "$APP.old" ]; then mv "$APP.old" "$APP" || ok=0; fi
  fi
  if [ "$ok" = 1 ]; then
    cp "$SRC/command.py" "$WORK/command" && chmod 755 "$WORK/command" && rm -rf "$APP.old" || ok=0
    if [ "$ok" = 1 ] && [ -d "$APP" ]; then mv "$APP" "$APP.old" || ok=0; fi
  fi
  if [ "$ok" = 1 ]; then
    if mkdir -p "$APP" && mv "$SRC" "$APP/ashelltest" && mv "$WORK/command" "$CMD.new" &&
       python3 "$CMD.new" --version && mv "$CMD.new" "$CMD"; then
      rm -rf "$APP.old"
    else
      ok=0
      rm -f "$CMD.new"
      echo "Could not put the a-Shell Test App in place."
      rm -rf "$APP"
      if [ -d "$APP.old" ]; then mv "$APP.old" "$APP"; fi
    fi
  fi
  rm -rf "$WORK"
  if [ "$ok" = 1 ]; then
    printf '\n\033[1;32m✓ The a-Shell Test App is installed.\033[0m\n\n'
    printf '\033[1mType \033[7m ashell-test \033[27m and press Return\033[0m\n'
    printf '\033[1mto open it.\033[0m\n\n'
  fi
fi
