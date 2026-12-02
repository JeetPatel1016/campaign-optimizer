#!/bin/sh
# Each tick: play any simulated days up to yesterday, then queue today's optimizer run.
# Between days a tick does nothing, so ticking once at start is safe: a fresh stack gets its
# first run right away instead of at the next SIM_TICK.
# supercronic doesn't expand variables in a crontab, so it is written from SIM_TICK here.
set -eu
TICK="campopt sim tick --post-run http://api:8000"
$TICK || echo "start-up tick failed; the next SIM_TICK will retry"
echo "${SIM_TICK} ${TICK}" > /tmp/crontab
exec supercronic /tmp/crontab
