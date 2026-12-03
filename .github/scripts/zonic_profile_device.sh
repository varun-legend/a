#!/usr/bin/env bash
set -euo pipefail

PKG="com.varunlegend.zonic"
APK="$1"
MEDIA_DIR="$2"
OUT_DIR="$3"
mkdir -p "$OUT_DIR"

adb wait-for-device
adb root || true
sleep 3
adb wait-for-device
until [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = "1" ]; do sleep 2; done

adb install -r -g "$APK"
adb shell pm grant "$PKG" android.permission.READ_MEDIA_AUDIO || true
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS || true
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0

adb shell mkdir -p /sdcard/Music/Profile
adb push "$MEDIA_DIR/." /sdcard/Music/Profile/
adb shell content call --uri content://media/external/file --method scan_volume --arg external_primary || true
sleep 8

python3 .github/scripts/zonic_profile_journey.py 3 45

PID="$(adb shell pidof "$PKG" | tr -d '\r' | awk '{print $1}')"
if [ -z "$PID" ]; then
  adb shell am start -W -n "$PKG/.app.MainActivity"
  sleep 5
  PID="$(adb shell pidof "$PKG" | tr -d '\r' | awk '{print $1}')"
fi
adb shell kill -s SIGUSR1 "$PID"
sleep 8

PROF="/data/misc/profiles/cur/0/$PKG/primary.prof"
adb shell ls -l "$PROF"
BASE_APK="$(adb shell pm path "$PKG" | head -1 | cut -d: -f2 | tr -d '\r')"
adb shell "/apex/com.android.art/bin/profman --dump-classes-and-methods --profile-file=$PROF --apk=$BASE_APK --dex-location=$BASE_APK" > "$OUT_DIR/profile-dump.txt"
wc -l "$OUT_DIR/profile-dump.txt"
