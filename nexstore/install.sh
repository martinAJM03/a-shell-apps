#!/bin/sh
# NexStore for a-Shell installer:
#   curl -fsSL https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/nexstore/install.sh | sh
# Same flow as BariStore's docs/install.sh: downloads this repository's
# tarball, puts the package in ~/Documents/.nexstore/app/nexstore and the
# `nexstore` command in ~/Documents/bin. Run it again to update.
# Set NEXSTORE_INSTALLER to use another copy of the root installer.
NEXSTORE_ONLY=1
export NEXSTORE_ONLY
INSTALLER="${NEXSTORE_INSTALLER:-https://raw.githubusercontent.com/martinAJM03/a-shell-apps/main/install.sh}"
TMP="${TMPDIR:-$HOME/Documents}/nexstore-installer.$$"
curl -fsSL -o "$TMP" "$INSTALLER" || {
  echo "The installer could not be downloaded: check the connection and run the line again."
  exit 1
}
sh "$TMP"
rc=$?
rm -f "$TMP"
exit $rc
