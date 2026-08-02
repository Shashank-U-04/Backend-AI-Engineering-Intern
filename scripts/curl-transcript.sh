#!/usr/bin/env bash
# Regenerate docs/curl-transcript.md by firing real requests at a running server.
#
# Usage:
#   uvicorn app.main:app &        # start the API first
#   bash scripts/curl-transcript.sh
set -euo pipefail

BASE="${BASE_URL:-http://localhost:8000}"
OUT="docs/curl-transcript.md"

if ! curl -sf "$BASE/health" > /dev/null; then
  echo "No server answering on $BASE - start it with 'uvicorn app.main:app' first." >&2
  exit 1
fi

curl -s -X POST "$BASE/reset" > /dev/null

{
  echo "# curl -i transcript"
  echo ""
  echo "Every response below was captured live against \`uvicorn app.main:app\` on"
  echo "$BASE — nothing here is hand-written."
  echo ""
  echo "Regenerate it yourself with \`bash scripts/curl-transcript.sh\`."
  echo ""
} > "$OUT"

run() {
  local heading="$1" command="$2"
  {
    echo "### $heading"
    echo '```console'
    echo "\$ $command"
    eval "$command" 2>&1
    echo ""
    echo '```'
    echo ""
  } >> "$OUT"
}

run "1. Create a task → 201" "curl -i -s -X POST $BASE/tasks -H 'Content-Type: application/json' -d '{\"title\":\"Buy milk\"}'"
run "2. List all tasks → 200" "curl -i -s $BASE/tasks"
run "3. Get one task → 200" "curl -i -s $BASE/tasks/4"
run "4. Update the title → 200" "curl -i -s -X PUT $BASE/tasks/4 -H 'Content-Type: application/json' -d '{\"title\":\"Buy oat milk\"}'"
run "5. Mark it done → 200" "curl -i -s -X PUT $BASE/tasks/4 -H 'Content-Type: application/json' -d '{\"done\":true}'"
run "6. Delete it → 204 (empty body)" "curl -i -s -X DELETE $BASE/tasks/4"
run "7. Confirm it is gone → 404" "curl -i -s $BASE/tasks/4"
run "8. Unknown id → 404" "curl -i -s $BASE/tasks/99"
run "9. Missing title → 400" "curl -i -s -X POST $BASE/tasks -H 'Content-Type: application/json' -d '{}'"
run "10. Blank title → 400" "curl -i -s -X POST $BASE/tasks -H 'Content-Type: application/json' -d '{\"title\":\"   \"}'"
run "11. Empty update body → 400" "curl -i -s -X PUT $BASE/tasks/1 -H 'Content-Type: application/json' -d '{}'"
run "12. Filter by done → 200" "curl -i -s '$BASE/tasks?done=true'"
run "13. Search by title → 200" "curl -i -s '$BASE/tasks?search=github'"
run "14. Paginate → 200" "curl -i -s '$BASE/tasks?limit=2&offset=1'"
run "15. Sort alphabetically → 200" "curl -i -s '$BASE/tasks?sort=title'"
run "16. Stats → 200" "curl -i -s $BASE/stats"
run "17. Health check → 200" "curl -i -s $BASE/health"

echo "Wrote $OUT"
