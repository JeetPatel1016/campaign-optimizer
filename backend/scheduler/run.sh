#!/bin/sh
# Each tick: play any simulated days up to yesterday, then queue today's optimizer run.
# Between days a tick does nothing.
# supercronic doesn't expand variables in a crontab, so it is written from SIM_TICK here.
set -eu
echo "${SIM_TICK} campopt sim tick --post-run http://api:8000" > /tmp/crontab
exec supercronic /tmp/crontab
