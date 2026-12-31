#!/bin/sh
# peakrss.sh CMD... — run CMD, sample the target process's peak RSS.
# Tracks the direct pid (the compiler process itself; the scheme/cc children
# of `tody build` are a separate cost). Prints "[peakrss] peak=<MB>MB".
"$@" &
pid=$!
peak=0
while kill -0 "$pid" 2>/dev/null; do
    r=$(awk '/^VmRSS:/{print $2}' "/proc/$pid/status" 2>/dev/null)
    [ -n "$r" ] && [ "$r" -gt "$peak" ] && peak=$r
    sleep 0.05
done
wait "$pid"
rc=$?
echo "[peakrss] peak=$((peak / 1024))MB"
exit $rc
