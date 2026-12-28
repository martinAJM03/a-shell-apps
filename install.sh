#!/bin/sh
# a-Shell App Library installer, modeled on BariStore's docs/install.sh:
#   curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh
# Puts the package in Documents/.ashell-test/app/ashelltest and the commands
# (ashell-test, app-library) in Documents/bin. Run it again to update.
#
# Set APP_LIBRARY_APP=pen or APP_LIBRARY_APP=hello to also install that app's
# command (pen-test, hello-ashell). apps/pen/install.sh and
# apps/hello/install.sh do this; the App Library runs them when the user taps
# Install.
#
# a-Shell's `sh` without -c is dash. No cd, no exit, no python3 -c (ios_system
# joins and splits a command's arguments again).

if [ "$TERM_PROGRAM" != "a-Shell" ]; then
  echo "The a-Shell App Library runs in a-Shell or a-Shell mini."
  echo "Open one of them and run this line there:"
  echo "  curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh"
else
  DOCS="$HOME/Documents"
  TARBALL="${ASHELL_TEST_TARBALL:-https://codeload.github.com/martinAJM03/a-shell-apps/tar.gz/refs/heads/main}"
  APP="$DOCS/.ashell-test/app"
  WORK="$DOCS/.ashell-test/install"
  APP_COMMAND=""
  case "${APP_LIBRARY_APP:-}" in
    pen) APP_COMMAND="pen-test" ;;
    hello) APP_COMMAND="hello-ashell" ;;
  esac
  COMMANDS="ashell-test app-library"
  if [ -n "$APP_COMMAND" ]; then
    COMMANDS="$COMMANDS $APP_COMMAND"
  fi

  ok=1
  rm -rf "$WORK"
  if ! mkdir -p "$WORK" "$DOCS/bin" 2>/dev/null; then
    echo "Cannot write in $DOCS."
    ok=0
  fi
  if [ "$ok" = 1 ]; then
    echo "Downloading the App Library..."
    curl -fsSL -o "$WORK/library.tar.gz" "$TARBALL" || { echo "The download failed: check the connection and run the line again."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    tar -xzf "$WORK/library.tar.gz" -C "$WORK" || { echo "The download is damaged: run the line again."; ok=0; }
  fi
  SRC=""
  if [ "$ok" = 1 ]; then
    for d in "$WORK"/*/ashelltest; do
      [ -f "$d/__init__.py" ] && [ -f "$d/command.py" ] && SRC="$d"
    done
    [ -n "$SRC" ] || { echo "The download holds no App Library."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    python3 "$SRC/validate.py" || { echo "The download is incomplete."; ok=0; }
  fi

  if [ "$ok" = 1 ]; then
    for c in $COMMANDS; do
      cp "$SRC/command.py" "$WORK/$c" && chmod 755 "$WORK/$c" || ok=0
    done
  fi
  if [ "$ok" = 1 ]; then
    if [ ! -d "$APP" ] && [ -d "$APP.old" ]; then mv "$APP.old" "$APP" || ok=0; fi
  fi
  if [ "$ok" = 1 ]; then
    rm -rf "$APP.old" || ok=0
    if [ "$ok" = 1 ] && [ -d "$APP" ]; then mv "$APP" "$APP.old" || ok=0; fi
  fi
  if [ "$ok" = 1 ]; then
    if mkdir -p "$APP" && mv "$SRC" "$APP/ashelltest"; then
      :
    else
      ok=0
      echo "Could not put the App Library in place."
      rm -rf "$APP"
      if [ -d "$APP.old" ]; then mv "$APP.old" "$APP"; fi
    fi
  fi
  if [ "$ok" = 1 ]; then
    for c in $COMMANDS; do
      if cp "$WORK/$c" "$DOCS/bin/$c.new" && chmod 755 "$DOCS/bin/$c.new" &&
         python3 "$DOCS/bin/$c.new" --version >/dev/null 2>&1 && mv "$DOCS/bin/$c.new" "$DOCS/bin/$c"; then
        :
      else
        ok=0
        rm -f "$DOCS/bin/$c.new"
      fi
    done
    if [ "$ok" = 1 ]; then
      rm -rf "$APP.old"
    else
      echo "Could not install the command."
    fi
  fi
  rm -rf "$WORK"
  if [ "$ok" = 1 ]; then
    printf '\n\033[1;32m✓ The App Library is installed.\033[0m\n\n'
    printf '\033[1mType \033[7m app-library \033[27m and press Return\033[0m\n'
    printf '\033[1mto open it. (ashell-test runs it too.)\033[0m\n\n'
    if [ -n "$APP_COMMAND" ]; then
      printf '\033[1mThe app command \033[7m %s \033[27m is installed.\033[0m\n\n' "$APP_COMMAND"
    fi
  fi
fi
