#!/usr/bin/env bash
# Smoke test of the deployed backend, run from outside the VM (your own computer works).
#
#   API_URL=https://kiola-messenger.duckdns.org \
#   FRONTEND_ORIGIN=https://kiola-messenger.vercel.app \
#   DEMO_EMAIL=health.admin@kiola.demo DEMO_PASSWORD='the demo password' \
#   bash deploy/smoke_test.sh
#
# It prints one line for each check (PASS or FAIL) and exits with the number of failed checks,
# so a script or a CI job can stop on it. It needs only bash and curl.
#
# Optional:
#   SMOKE_ALLOW_HTTP=1   the API is served over plain HTTP (a test on a development machine):
#                        the redirect check is skipped.
#   SMOKE_CLOSED_PORTS   ports that must NOT answer (default: 5432 6379 8000 9000 9001).

set -u

: "${API_URL:?Set API_URL, for example https://kiola-messenger.duckdns.org}"
: "${FRONTEND_ORIGIN:?Set FRONTEND_ORIGIN, for example https://kiola-messenger.vercel.app}"
: "${DEMO_EMAIL:?Set DEMO_EMAIL (a demo account)}"
: "${DEMO_PASSWORD:?Set DEMO_PASSWORD (its password)}"

API_URL="${API_URL%/}"
FRONTEND_ORIGIN="${FRONTEND_ORIGIN%/}"
HOST="${API_URL#*://}"
HOST="${HOST%%/*}"
HOST_NAME="${HOST%%:*}"
CLOSED_PORTS="${SMOKE_CLOSED_PORTS:-5432 6379 8000 9000 9001}"
OTHER_ORIGIN="https://not-allowed.example"

failures=0

pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; failures=$((failures + 1)); }
check() { # check "name" <exit code of the test>
  if [ "$2" -eq 0 ]; then pass "$1"; else fail "$1"; fi
}

# The headers of a request, lower-cased, without the carriage returns.
headers_of() { curl -s -o /dev/null -D - --max-time 15 "$@" | tr -d '\r' | tr 'A-Z' 'a-z'; }

# --- 1. The health check answers.
body=$(curl -s --max-time 15 "$API_URL/health")
echo "$body" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'
check "health check answers {\"status\": \"ok\"} at $API_URL/health" $?

# --- 2. HTTP is sent to HTTPS (only when the API is meant to be served over HTTPS).
if [ "${SMOKE_ALLOW_HTTP:-0}" = "1" ]; then
  printf 'SKIP  HTTP is redirected to HTTPS (SMOKE_ALLOW_HTTP=1)\n'
else
  status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "http://$HOST/health")
  location=$(headers_of "http://$HOST/health" | sed -n 's/^location: *//p')
  case "$status" in 301 | 302 | 307 | 308) [ "${location#https://}" != "$location" ]; rc=$? ;; *) rc=1 ;; esac
  check "HTTP is redirected to HTTPS (status $status)" $rc
fi

# --- 3. CORS: the frontend origin is allowed, another origin is not.
allowed=$(headers_of -X OPTIONS "$API_URL/api/v1/users/login" \
  -H "Origin: $FRONTEND_ORIGIN" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type" | sed -n 's/^access-control-allow-origin: *//p')
[ "$allowed" = "$(printf '%s' "$FRONTEND_ORIGIN" | tr 'A-Z' 'a-z')" ]
check "CORS allows the frontend origin $FRONTEND_ORIGIN" $?

other=$(headers_of -X OPTIONS "$API_URL/api/v1/users/login" \
  -H "Origin: $OTHER_ORIGIN" \
  -H "Access-Control-Request-Method: POST" | sed -n 's/^access-control-allow-origin: *//p')
[ -z "$other" ]
check "CORS refuses another origin ($OTHER_ORIGIN)" $?

# --- 4. The internal ports are closed from the outside.
for port in $CLOSED_PORTS; do
  if (exec 3<>"/dev/tcp/$HOST_NAME/$port") 2>/dev/null; then
    exec 3<&- 3>&-
    fail "port $port is closed (it answers)"
  else
    pass "port $port is closed"
  fi
done

# --- 5. A demo account signs in, and its token opens the dashboard.
login=$(curl -s --max-time 30 -X POST "$API_URL/api/v1/users/login" \
  -H "Content-Type: application/json" \
  -H "Origin: $FRONTEND_ORIGIN" \
  --data "{\"email\": \"$DEMO_EMAIL\", \"password\": \"$DEMO_PASSWORD\"}")
echo "$login" | grep -q '"success"[[:space:]]*:[[:space:]]*true'
check "the demo account $DEMO_EMAIL signs in" $?

token=$(printf '%s' "$login" | sed -n 's/.*"access_token"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')
if [ -n "$token" ]; then
  summary=$(curl -s --max-time 30 -H "Authorization: Bearer $token" "$API_URL/api/v1/dashboard/summary")
  echo "$summary" | grep -q '"success"[[:space:]]*:[[:space:]]*true'
  check "the token opens the dashboard summary" $?
else
  fail "the token opens the dashboard summary (no token)"
fi

echo
if [ "$failures" -eq 0 ]; then
  echo "All checks passed."
else
  echo "$failures check(s) failed."
fi
exit "$failures"
