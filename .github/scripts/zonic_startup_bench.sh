#!/usr/bin/env bash
set -euo pipefail

PKG="com.varunlegend.zonic"
WITH_APK="$1"
WITHOUT_APK="$2"
OUT_DIR="$3"
RUNS="${4:-15}"
mkdir -p "$OUT_DIR"
CSV="$OUT_DIR/startup.csv"
echo "apk,mode,run,total_ms,wait_ms" > "$CSV"

adb wait-for-device
adb root || true
sleep 3
adb wait-for-device
until [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = "1" ]; do sleep 2; done
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0

measure() {
  local label="$1" apk="$2"
  adb uninstall "$PKG" >/dev/null 2>&1 || true
  adb install -r -g "$apk"
  adb shell pm grant "$PKG" android.permission.READ_MEDIA_AUDIO || true
  adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS || true
  adb shell am start -W -n "$PKG/.app.MainActivity" > /dev/null
  sleep 12
  adb shell am force-stop "$PKG"
  for mode in speed-profile verify; do
    adb shell cmd package compile -f -m "$mode" "$PKG" > /dev/null
    adb shell dumpsys package dexopt 2>/dev/null | grep -A3 "$PKG" | head -6 || true
    for run in $(seq 1 "$RUNS"); do
      adb shell am force-stop "$PKG"
      sleep 2
      adb shell "sync; echo 3 > /proc/sys/vm/drop_caches" || true
      out="$(adb shell am start -W -n "$PKG/.app.MainActivity" | tr -d '\r')"
      total="$(echo "$out" | awk -F': ' '/TotalTime/ {print $2}')"
      wait="$(echo "$out" | awk -F': ' '/WaitTime/ {print $2}')"
      echo "$label,$mode,$run,${total:-0},${wait:-0}" >> "$CSV"
      sleep 3
    done
  done
}

measure with "$WITH_APK"
measure without "$WITHOUT_APK"

python3 - "$CSV" <<'PY' | tee "$OUT_DIR/summary.md"
import csv
import statistics
import sys

rows = list(csv.DictReader(open(sys.argv[1])))
print("| APK | Compile mode | Runs | Median ms | Mean ms | Min ms | Max ms |")
print("|---|---|---|---|---|---|---|")
medians = {}
for apk in ("with", "without"):
    for mode in ("speed-profile", "verify"):
        values = [int(r["total_ms"]) for r in rows if r["apk"] == apk and r["mode"] == mode and int(r["total_ms"]) > 0]
        if not values:
            continue
        medians[(apk, mode)] = statistics.median(values)
        print(f"| {apk} profile | {mode} | {len(values)} | {statistics.median(values):.0f} | {statistics.mean(values):.0f} | {min(values)} | {max(values)} |")
base = medians.get(("without", "speed-profile"))
prof = medians.get(("with", "speed-profile"))
if base and prof:
    print()
    print(f"Startup with your profile vs without (both compiled speed-profile): {base:.0f} ms -> {prof:.0f} ms ({(base - prof) / base * 100:+.1f}% faster)")
PY
