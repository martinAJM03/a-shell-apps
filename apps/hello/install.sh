#!/bin/sh
# Hello a-Shell app installer for a-Shell:
#   curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/apps/hello/install.sh | sh
# Runs the App Library installer with APP_LIBRARY_APP=hello. That installs
# the package and the `hello-ashell` command; it opens the Hello page.
APP_LIBRARY_APP=hello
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
