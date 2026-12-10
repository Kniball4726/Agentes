#!/usr/bin/env bash
# Compila el APK release de stockagent_mobile con reintentos y diagnostico.
# Ante un fallo publica las lineas clave como anotacion ::error:: (visible via
# API/UI sin permisos de admin) y el resumen en $GITHUB_STEP_SUMMARY.
set -uo pipefail

APP_DIR="${1:-stockagent_mobile}"
OUT_APK="${2:-StockAgent-Android.apk}"
LOG_DIR="${APK_LOG_DIR:-build_logs}"
MAX_ATTEMPTS="${APK_MAX_ATTEMPTS:-2}"

mkdir -p "$LOG_DIR"
LOG_DIR="$(cd "$LOG_DIR" && pwd)"
ROOT_DIR="$(pwd)"

escape_annotation() {
  local s="$1"
  s="${s//'%'/'%25'}"
  s="${s//$'\r'/'%0D'}"
  s="${s//$'\n'/'%0A'}"
  printf '%s' "$s"
}

report_failure() {
  local log_file="$1"
  local key_lines
  key_lines="$(grep -E -A6 "What went wrong|FAILURE:|Error:|error:|Exception|Could not|Unsupported|requires|not found" "$log_file" | head -n 60)"
  if [ -z "$key_lines" ]; then
    key_lines="$(tail -n 40 "$log_file")"
  fi
  echo "::error title=Build Flutter Release APK::$(escape_annotation "$key_lines")"
  {
    echo "## Fallo al compilar el APK"
    echo '```'
    tail -n 80 "$log_file"
    echo '```'
  } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
}

cd "$APP_DIR" || exit 1

FLUTTER_VERSION="$(flutter --version 2>&1 | head -n 1)"
echo "::notice title=Flutter SDK::$(escape_annotation "$FLUTTER_VERSION / $(java -version 2>&1 | head -n 1)")"

if ! flutter pub get 2>&1 | tee "$LOG_DIR/pub_get.log"; then
  report_failure "$LOG_DIR/pub_get.log"
  exit 1
fi

BUILD_FLAGS=(--release)
if flutter build apk -h 2>/dev/null | grep -q -- "--android-skip-build-dependency-validation"; then
  BUILD_FLAGS+=(--android-skip-build-dependency-validation)
fi

for attempt in $(seq 1 "$MAX_ATTEMPTS"); do
  log_file="$LOG_DIR/build_attempt_${attempt}.log"
  echo "Compilando APK (intento ${attempt}/${MAX_ATTEMPTS})..."
  if flutter build apk "${BUILD_FLAGS[@]}" 2>&1 | tee "$log_file"; then
    cp build/app/outputs/flutter-apk/app-release.apk "$ROOT_DIR/$OUT_APK"
    echo "APK generado: $OUT_APK"
    exit 0
  fi
  if [ "$attempt" -eq "$MAX_ATTEMPTS" ]; then
    report_failure "$log_file"
    exit 1
  fi
  sleep $((attempt * 15))
done
