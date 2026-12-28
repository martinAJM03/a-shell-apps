#!/bin/sh
# Pen Test app installer for a-Shell:
#   curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/apps/pen/install.sh | sh
# Runs the App Library installer with APP_LIBRARY_APP=pen. That installs the
# package and the `pen-test` command; `pen-test` opens the drawing page.
APP_LIBRARY_APP=pen
export APP_LIBRARY_APP
INSTALLER="${ASHELL_TEST_INSTALLER:-https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh}"
TMP="${TMPDIR:-$HOME/Documents}/ashell-app-installer.$$"
curl -fsSL -o "$TMP" "$INSTALLER" || {
  echo "The installer could not be downloaded: check the connection and run the line again."
  exit 1
}
sh "$TMP"
rc=$?
rm -f "$TMP"
exit $rc
