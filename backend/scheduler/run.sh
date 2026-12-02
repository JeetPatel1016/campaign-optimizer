#!/bin/sh
# Each tick: play the next simulated day, then queue the optimizer run for it.
# supercronic doesn't expand variables in a crontab, so it is written from SIM_TICK here.
set -eu
echo "${SIM_TICK} campopt sim tick --post-run http://api:8000" > /tmp/crontab
exec supercronic /tmp/crontab
