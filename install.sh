#!/bin/sh
# a-Shell App Library and NexStore installer, modeled on BariStore's docs/install.sh:
#   curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh
# Installs:
#   App Library - package in Documents/.ashell-test/app/ashelltest,
#                 commands ashell-test and app-library in Documents/bin
#   NexStore    - package in Documents/.nexstore/app/nexstore,
#                 command nexstore in Documents/bin
# Set NEXSTORE_ONLY=1 to install only NexStore (nexstore/install.sh does this).
# Set APP_LIBRARY_APP=pen or APP_LIBRARY_APP=hello to also install that app's
# command (pen-test, hello-ashell). apps/pen/install.sh and
# apps/hello/install.sh do this; the App Library runs them when the user taps
# Install.
#
# a-Shell's `sh` without -c is dash. No cd, no exit, no python3 -c (ios_system
# joins and splits a command's arguments again).

if [ "$TERM_PROGRAM" != "a-Shell" ]; then
  echo "The a-Shell App Library and NexStore run in a-Shell or a-Shell mini."
  echo "Open one of them and run this line there:"
  echo "  curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh | sh"
else
  DOCS="$HOME/Documents"
  TARBALL="${ASHELL_TEST_TARBALL:-${NEXSTORE_TARBALL:-https://codeload.github.com/martinAJM03/a-shell-apps/tar.gz/refs/heads/main}}"
  WORK="$DOCS/.a-shell-apps/install"
  APP="$DOCS/.ashell-test/app"
  NEX_APP="$DOCS/.nexstore/app"
  APP_COMMAND=""
  case "${APP_LIBRARY_APP:-}" in
    pen) APP_COMMAND="pen-test" ;;
    hello) APP_COMMAND="hello-ashell" ;;
  esac
  INSTALL_LIBRARY=1
  if [ "${NEXSTORE_ONLY:-0}" = "1" ]; then
    INSTALL_LIBRARY=0
    APP_COMMAND=""
  fi
  COMMANDS=""
  if [ "$INSTALL_LIBRARY" = 1 ]; then
    COMMANDS="ashell-test app-library"
    if [ -n "$APP_COMMAND" ]; then
      COMMANDS="$COMMANDS $APP_COMMAND"
    fi
  fi
  COMMANDS="$COMMANDS nexstore"

  ok=1
  rm -rf "$WORK"
  if ! mkdir -p "$WORK" "$DOCS/bin" 2>/dev/null; then
    echo "Cannot write in $DOCS."
    ok=0
  fi
  if [ "$ok" = 1 ]; then
    echo "Downloading the a-Shell apps..."
    curl -fsSL -o "$WORK/apps.tar.gz" "$TARBALL" || { echo "The download failed: check the connection and run the line again."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    tar -xzf "$WORK/apps.tar.gz" -C "$WORK" || { echo "The download is damaged: run the line again."; ok=0; }
  fi
  LIB_SRC=""
  NEX_SRC=""
  if [ "$ok" = 1 ] && [ "$INSTALL_LIBRARY" = 1 ]; then
    for d in "$WORK"/*/ashelltest; do
      [ -f "$d/__init__.py" ] && [ -f "$d/command.py" ] && LIB_SRC="$d"
    done
    [ -n "$LIB_SRC" ] || { echo "The download holds no App Library."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    for d in "$WORK"/*/nexstore; do
      [ -f "$d/__init__.py" ] && [ -f "$d/command.py" ] && NEX_SRC="$d"
    done
    [ -n "$NEX_SRC" ] || { echo "The download holds no NexStore."; ok=0; }
  fi
  if [ "$ok" = 1 ] && [ "$INSTALL_LIBRARY" = 1 ]; then
    python3 "$LIB_SRC/validate.py" || { echo "The App Library download is incomplete."; ok=0; }
  fi
  if [ "$ok" = 1 ]; then
    python3 "$NEX_SRC/validate.py" || { echo "The NexStore download is incomplete."; ok=0; }
  fi

  if [ "$ok" = 1 ]; then
    if [ "$INSTALL_LIBRARY" = 1 ]; then
      for c in ashell-test app-library $APP_COMMAND; do
        cp "$LIB_SRC/command.py" "$WORK/$c" && chmod 755 "$WORK/$c" || ok=0
      done
    fi
    if [ "$ok" = 1 ]; then
      cp "$NEX_SRC/command.py" "$WORK/nexstore" && chmod 755 "$WORK/nexstore" || ok=0
    fi
  fi

  # Swap the App Library package into place.
  if [ "$ok" = 1 ] && [ "$INSTALL_LIBRARY" = 1 ]; then
    if [ ! -d "$APP" ] && [ -d "$APP.old" ]; then mv "$APP.old" "$APP" || ok=0; fi
    if [ "$ok" = 1 ]; then
      rm -rf "$APP.old" || ok=0
      if [ "$ok" = 1 ] && [ -d "$APP" ]; then mv "$APP" "$APP.old" || ok=0; fi
    fi
    if [ "$ok" = 1 ]; then
      if mkdir -p "$APP" && mv "$LIB_SRC" "$APP/ashelltest"; then
        :
      else
        ok=0
        echo "Could not put the App Library in place."
        rm -rf "$APP"
        if [ -d "$APP.old" ]; then mv "$APP.old" "$APP"; fi
      fi
    fi
  fi
  # Swap the NexStore package into place.
  if [ "$ok" = 1 ]; then
    if [ ! -d "$NEX_APP" ] && [ -d "$NEX_APP.old" ]; then mv "$NEX_APP.old" "$NEX_APP" || ok=0; fi
    if [ "$ok" = 1 ]; then
      rm -rf "$NEX_APP.old" || ok=0
      if [ "$ok" = 1 ] && [ -d "$NEX_APP" ]; then mv "$NEX_APP" "$NEX_APP.old" || ok=0; fi
    fi
    if [ "$ok" = 1 ]; then
      if mkdir -p "$NEX_APP" && mv "$NEX_SRC" "$NEX_APP/nexstore"; then
        :
      else
        ok=0
        echo "Could not put NexStore in place."
        rm -rf "$NEX_APP"
        if [ -d "$NEX_APP.old" ]; then mv "$NEX_APP.old" "$NEX_APP"; fi
      fi
    fi
  fi

  # Install the commands after the packages are in place.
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
  fi
  if [ "$ok" = 1 ]; then
    rm -rf "$APP.old" "$NEX_APP.old"
  else
    echo "Could not install the commands."
  fi
  rm -rf "$WORK"
  rmdir "$DOCS/.a-shell-apps" 2>/dev/null || true

  if [ "$ok" = 1 ]; then
    if [ "$INSTALL_LIBRARY" = 1 ]; then
      printf '\n\033[1;32m✓ The App Library is installed.\033[0m\n\n'
      printf '\033[1mType \033[7m app-library \033[27m and press Return\033[0m\n'
      printf '\033[1mto open it. (ashell-test runs it too.)\033[0m\n\n'
      if [ -n "$APP_COMMAND" ]; then
        printf '\033[1mThe app command \033[7m %s \033[27m is installed.\033[0m\n\n' "$APP_COMMAND"
      fi
    fi
    printf '\033[1;32m✓ NexStore for a-Shell is installed.\033[0m\n\n'
    printf '\033[1mType \033[7m nexstore \033[27m and press Return\033[0m\n'
    printf '\033[1mto open it.\033[0m\n\n'
  else
    echo "The install did not finish. Run the line again."
  fi
fi
