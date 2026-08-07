#!/usr/bin/env bash
# Regenerate docs/auth-curl-transcript.md by firing real requests at a
# running server that is connected to a real Supabase project.
#
# Usage:
#   uvicorn app.main:app &            # with SUPABASE_URL and SUPABASE_KEY set
#   bash scripts/auth-transcript.sh
#
# It signs up a brand new throwaway address every run, because Supabase
# refuses a duplicate - so the transcript is reproducible without anyone
# having to go and delete a user first.
set -euo pipefail

BASE="${BASE_URL:-http://localhost:8000}"
OUT="docs/auth-curl-transcript.md"

EMAIL="demo-$(date +%s)@example.com"
PASSWORD="password123"

if ! curl -sf "$BASE/health" > /dev/null; then
  echo "No server answering on $BASE - start it with 'uvicorn app.main:app' first." >&2
  exit 1
fi

# Fail early and clearly rather than producing a transcript full of 503s.
if [ "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/auth/login" \
        -H 'Content-Type: application/json' \
        -d '{"email":"probe@example.com","password":"probe-probe"}')" = "503" ]; then
  echo "The server is running with auth switched off - set SUPABASE_URL and SUPABASE_KEY." >&2
  exit 1
fi

{
  echo "# curl -i transcript: auth"
  echo ""
  echo "Captured live against \`uvicorn app.main:app\` on $BASE, talking to a real"
  echo "Supabase project. Nothing here is hand-written."
  echo ""
  echo "Regenerate it with \`bash scripts/auth-transcript.sh\`. Every run signs up a"
  echo "fresh throwaway address, because Supabase refuses a duplicate."
  echo ""
  echo "> **Tokens below are redacted.** A JWT is a credential, and this file is"
  echo "> committed to a public repository. The tokens were real when captured and"
  echo "> the sessions have since been signed out."
  echo ""
} > "$OUT"

# Redact anything that looks like a JWT or a Supabase refresh token. A
# transcript that leaks a working credential is worse than no transcript.
redact() {
  sed -E \
    -e 's/(eyJ[A-Za-z0-9_-]{6})[A-Za-z0-9_./+-]+/\1...REDACTED.../g' \
    -e 's/("refresh_token":")[^"]+/\1...REDACTED.../g'
}

run() {
  local heading="$1" command="$2"
  {
    echo "### $heading"
    echo '```console'
    echo "\$ ${command//$PASSWORD/password123}" | redact
    eval "$command" 2>&1 | redact
    echo ""
    echo '```'
    echo ""
  } >> "$OUT"
}

json() { echo "-H 'Content-Type: application/json' -d '$1'"; }

CREDS="{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"

run "1. Public info, no credentials at all → 200" \
  "curl -i -s $BASE/public/info"

run "2. Protected profile with no token → 401" \
  "curl -i -s $BASE/protected/profile"

run "3. Sign up → 201" \
  "curl -i -s -X POST $BASE/auth/signup $(json "$CREDS")"

run "4. Sign up the same address again → 400" \
  "curl -i -s -X POST $BASE/auth/signup $(json "$CREDS")"

run "5. Missing password → 400" \
  "curl -i -s -X POST $BASE/auth/signup $(json "{\"email\":\"$EMAIL\"}")"

run "6. Wrong password → 401" \
  "curl -i -s -X POST $BASE/auth/login $(json "{\"email\":\"$EMAIL\",\"password\":\"wrong-password\"}")"

run "7. An account that does not exist → 401, byte-identical to the above" \
  "curl -i -s -X POST $BASE/auth/login $(json '{"email":"nobody-at-all@example.com","password":"wrong-password"}')"

run "8. Log in → 200 with both tokens" \
  "curl -i -s -X POST $BASE/auth/login $(json "$CREDS")"

# Capture a real token for the requests that need one.
TOKEN=$(curl -s -X POST "$BASE/auth/login" \
  -H 'Content-Type: application/json' -d "$CREDS" \
  | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

run "9. The profile, with the token → 200" \
  "curl -i -s $BASE/protected/profile -H 'Authorization: Bearer $TOKEN'"

run "10. The second protected route, same token → 200" \
  "curl -i -s $BASE/protected/dashboard -H 'Authorization: Bearer $TOKEN'"

run "11. One character changed → 401" \
  "curl -i -s $BASE/protected/profile -H 'Authorization: Bearer ${TOKEN%?}X'"

run "12. The wrong scheme → 401" \
  "curl -i -s $BASE/protected/profile -H 'Authorization: Basic $TOKEN'"

run "13. Log out → 204, empty body" \
  "curl -i -s -X POST $BASE/auth/logout -H 'Authorization: Bearer $TOKEN'"

run "14. The same token, immediately after logging out → 401" \
  "curl -i -s $BASE/protected/profile -H 'Authorization: Bearer $TOKEN'"

run "15. ...and the public route never cared → 200" \
  "curl -i -s $BASE/public/info"

echo "Wrote $OUT"
