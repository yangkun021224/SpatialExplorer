#!/usr/bin/env bash
# Robust resumable downloader for flaky networks (errno 104 connection resets).
# - flock guarantees at most one writer per output file
# - pre-kills any straggling curl writing to the same output path
# - truncates the local file if it grew past the remote size (overlap from past SIGKILLs)
# - resumes with curl -C - until local size == remote Content-Length, or max retries hit
#
# Usage: robust_download.sh <url> <out_path> [max_retries] [extra_curl_args...]
set -u

URL="$1"
OUT="$2"
MAX="${3:-200}"
shift 3 2>/dev/null || shift $#
EXTRA=("$@")

LOCK="${OUT}.lock"
mkdir -p "$(dirname "$OUT")"

# Acquire exclusive lock so concurrent invocations on the same OUT serialize.
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "[SKIP] another robust_download is already writing to $OUT (lock held); exiting."
  exit 0
fi

# Kill any straggling curl still writing to this output (defense-in-depth).
pkill -9 -f "curl.*-o[[:space:]]+${OUT}" 2>/dev/null || true
sleep 1

# Discover remote size (follow redirects).
remote_size() {
  curl -sIL -m 30 "${EXTRA[@]}" "$URL" 2>/dev/null \
    | tr -d '\r' | awk -F': ' 'tolower($1)=="content-length"{v=$2} END{print v}'
}

RSIZE="$(remote_size)"
if [[ -z "${RSIZE:-}" || "$RSIZE" -le 0 ]]; then
  echo "[WARN] could not determine remote size for $URL; will retry until curl exits 0"
fi

# If the local file overran (past kills caused overlap writes), truncate back to a safe offset.
if [[ -f "$OUT" && -n "${RSIZE:-}" && "$RSIZE" -gt 0 ]]; then
  LOCAL=$(stat -c%s "$OUT" 2>/dev/null || echo 0)
  if [[ "$LOCAL" -gt "$RSIZE" ]]; then
    SAFE=$(( RSIZE - 1048576 ))
    [[ "$SAFE" -lt 0 ]] && SAFE=0
    echo "[FIX] $OUT was $LOCAL > remote $RSIZE; truncating to $SAFE (1 MB back) before resume"
    truncate -s "$SAFE" "$OUT"
  fi
fi

attempt=0
while :; do
  attempt=$((attempt+1))
  LOCAL=0
  [[ -f "$OUT" ]] && LOCAL=$(stat -c%s "$OUT" 2>/dev/null || echo 0)

  if [[ -n "${RSIZE:-}" && "$RSIZE" -gt 0 && "$LOCAL" -ge "$RSIZE" ]]; then
    echo "[OK] $OUT complete: $LOCAL / $RSIZE bytes (attempt $attempt)"
    exit 0
  fi

  echo "[$(date '+%H:%M:%S')] attempt $attempt: $LOCAL / ${RSIZE:-?} bytes — resuming $OUT"
  curl -L -C - -s -S --connect-timeout 30 --max-time 1800 "${EXTRA[@]}" -o "$OUT" "$URL"
  rc=$?

  LOCAL=$(stat -c%s "$OUT" 2>/dev/null || echo 0)

  # Guard: if curl somehow wrote past RSIZE, truncate back before next loop.
  if [[ -n "${RSIZE:-}" && "$RSIZE" -gt 0 && "$LOCAL" -gt "$RSIZE" ]]; then
    SAFE=$(( RSIZE - 1048576 ))
    [[ "$SAFE" -lt 0 ]] && SAFE=0
    echo "[FIX] overflow detected ($LOCAL > $RSIZE); truncating to $SAFE"
    truncate -s "$SAFE" "$OUT"
    LOCAL=$SAFE
  fi

  if [[ -n "${RSIZE:-}" && "$RSIZE" -gt 0 && "$LOCAL" -ge "$RSIZE" ]]; then
    echo "[OK] $OUT complete: $LOCAL / $RSIZE bytes"
    exit 0
  fi
  if [[ -z "${RSIZE:-}" || "$RSIZE" -le 0 ]]; then
    if [[ $rc -eq 0 ]]; then
      echo "[OK] $OUT curl exit 0 (size unknown), size=$LOCAL"
      exit 0
    fi
  fi

  if [[ $attempt -ge $MAX ]]; then
    echo "[FAIL] $OUT gave up after $attempt attempts ($LOCAL / ${RSIZE:-?})"
    exit 1
  fi
  sleep 3
done
