#!/bin/sh
# Starts the app in the container as an ordinary user.
#
# The container starts as root for one job only: giving the data folder to
# the user the app runs as. That user is whoever owns the folder you mounted
# at /app/data (so the files stay yours on the host), or the built-in user
# "fiop" when root owns it. Files an older version wrote as root are handed
# over too. Then root is given up for good and the app starts.
set -e
if [ "$(id -u)" = "0" ]; then
  owner="$(stat -c '%u:%g' /app/data)"
  if [ "${owner%%:*}" = "0" ]; then
    owner="$(id -u fiop):$(id -g fiop)"
  fi
  chown -R "$owner" /app/data 2>/dev/null || echo "Could not hand /app/data to user $owner; saving may fail." >&2
  exec setpriv --reuid="${owner%%:*}" --regid="${owner##*:}" --clear-groups "$@"
fi
exec "$@"
