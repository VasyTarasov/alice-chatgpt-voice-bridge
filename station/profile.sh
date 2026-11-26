#!/bin/sh
# Temporary launcher override. Does not modify the vendor launch configuration.
set -eu
BASE=/data/opt/codex-voice
Q=/system/vendor/quasar
cancel_guard() {
    rm -f "$BASE/rollback.pending"
    # Guards check a marker after sleeping; no broad PID matching or killing.
}
case "${1:-}" in
guard)
    sleep 180
    if [ -f "$BASE/rollback.pending" ] && [ "$(cat "$BASE/rollback.pending")" = "${2:-}" ]; then
        rm -f "$BASE/rollback.pending"
        unset ALSA_CONFIG_PATH LD_PRELOAD
        "$Q/q" restart
    fi
    ;;
bridge)
    test -s "$BASE/launch.bridge.json"
    test -s "$BASE/vqe_tap.so"
    # An existing unfinished trial must finish or be restored first.
    test ! -f "$BASE/rollback.pending"
    trial="$(date +%s)-$$"
    printf '%s' "$trial" > "$BASE/rollback.pending"
    nohup "$BASE/profile.sh" guard "$trial" >/dev/null 2>&1 </dev/null &
    "$Q/q" stop || true
    if pidof quasar_launcher2 >/dev/null; then exit 1; fi
    cd /data/quasar
    export CA_CERTIFICATES="$Q/ca-certificates.crt"
    export LD_LIBRARY_PATH="$Q/libs"
    ulimit -n 10240
    ulimit -s 1024
    nohup "$Q/quasar_launcher2" "$BASE/launch.bridge.json" >"$BASE/launcher.log" 2>&1 </dev/null &
    sleep 1
    ;;
commit) cancel_guard ;;
stock)
    cancel_guard
    rm -f "$BASE/enabled"
    unset ALSA_CONFIG_PATH LD_PRELOAD
    "$Q/q" restart
    ;;
*) echo 'Usage: profile.sh bridge|commit|stock|guard' >&2; exit 2 ;;
esac
