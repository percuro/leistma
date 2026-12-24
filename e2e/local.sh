#!/usr/bin/env bash
# Build the image and run every end-to-end test against it, on this machine.
#
#   e2e/local.sh                 both browsers; each in three parts, all six at the same time (two to three minutes)
#   e2e/local.sh chromium        one of them (chromium or webkit)
#   e2e/local.sh all tests/keys.spec.ts     only these tests (further arguments go to Playwright)
#   ENGINE=docker e2e/local.sh   with Docker instead of Podman
#   E2E_SERVER_LOG=server e2e/local.sh   keep what the instances logged: server-chromium-design.log …
#   E2E_SHOTS=/some/folder e2e/local.sh  chromium tests/design.spec.ts   pictures of every page
#
# Every part has an instance of its own (ports 8000 to 8060); Dex (5556) runs on the host
# network. Chromium runs from e2e/node_modules; WebKit runs inside the Playwright container, so it
# also works on systems where WebKit cannot start.
# Everything it starts is removed at the end.
set -euo pipefail

engine="${ENGINE:-podman}"
only="${1:-all}"
shift || true
case "$only" in
  all) browsers=(chromium webkit) ;;
  chromium | webkit) browsers=("$only") ;;
  *) echo "Unknown browser: $only (chromium, webkit or all)" >&2; exit 2 ;;
esac
# About the same time each; a test file that is not named here belongs to "rest".
# The ports are known to Dex (e2e/oidc/dex.yaml).
declare -A files=([design]="design oidc" [a11y]="accessibility")
declare -A port=(
  [chromium-design]=8000 [chromium-rest]=8010 [chromium-a11y]=8050
  [webkit-design]=8030 [webkit-rest]=8040 [webkit-a11y]=8060
)
groups=(design a11y rest)
# Single files are not worth several instances
[ $# -gt 0 ] && groups=(rest)
parts=()
for browser in "${browsers[@]}"; do for group in "${groups[@]}"; do parts+=("$browser-$group"); done; done
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
name="app-e2e-$$"
dex="dex-e2e-$$"
# SELinux hosts need the label on bind mounts; Docker on other systems ignores it
label=":z"

cleanup() {
  for part in "${parts[@]}"; do
    if [ -n "${E2E_SERVER_LOG:-}" ]; then "$engine" logs "$name-$part" > "$E2E_SERVER_LOG-$part.log" 2>&1 || true; fi
    "$engine" rm -f "$name-$part" > /dev/null 2>&1 || true
  done
  "$engine" rm -f "$dex" > /dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT

"$engine" build -q -t leistma:e2e "$root" > /dev/null
"$engine" run -d --name "$dex" --network host \
  -v "$root/e2e/oidc/dex.yaml:/etc/dex/config.yaml:ro,z" \
  ghcr.io/dexidp/dex:v2.46.1 dex serve /etc/dex/config.yaml > /dev/null

start_instance() {
  local part="$1" base="http://localhost:${port[$1]}"
  mkdir -m 777 "$work/mail-$part" "$work/push-$part"
  "$engine" run -d --name "$name-$part" --network host -e PUBLIC_URL="$base" \
    -e OIDC_ISSUER=http://localhost:5556/dex -e OIDC_CLIENT_ID=app -e OIDC_CLIENT_SECRET=app-e2e-secret -e OIDC_LABEL=Dex \
    -e REGISTRATION=open -e TERMS_URL=https://example.org/terms -e IMPRINT_URL=https://example.org/imprint \
    -e VORZIMMA_URL=https://home.example.org \
    -e "MAIL_FROM=App <noreply@example.org>" -e MAIL_DIR=/mail -v "$work/mail-$part:/mail$label" \
    -e PUSH_DIR=/push -v "$work/push-$part:/push$label" \
    leistma:e2e \
    sh -c "alembic upgrade head && exec uvicorn app.web:application --host 0.0.0.0 --port ${port[$part]} --proxy-headers --forwarded-allow-ips='*'" > /dev/null
}

setup_token() {
  local part="$1" token
  for _ in $(seq 1 60); do
    curl -fsS "http://localhost:${port[$part]}/api/health" > /dev/null 2>&1 && break
    sleep 1
  done
  token="$("$engine" logs "$name-$part" 2>&1 | grep -E '^    [A-Za-z0-9_-]{20,}$' | tail -1 | tr -d ' ')"
  test -n "$token" || { echo "The instance did not start:" >&2; "$engine" logs "$name-$part" >&2; return 1; }
  echo "$token"
}

cd "$root/e2e"
test -d node_modules || npm ci
version="$(node -p "require('@playwright/test/package.json').version")"

files_of() {
  local file spec
  for file in tests/*.spec.ts; do
    spec="$(basename "$file" .spec.ts)"
    if [ "$1" = rest ]; then
      [[ " ${files[*]} " == *" $spec "* ]] || echo "$file"
    else
      [[ " ${files[$1]} " == *" $spec "* ]] && echo "$file"
    fi
  done
  return 0
}

run_tests() {
  local part="$1"; shift
  local options=(--output="test-results/$part" "$@")
  [ $# -gt 0 ] || mapfile -t -O "${#options[@]}" options < <(files_of "${part##*-}")
  export E2E_SETUP_TOKEN E2E_BASE_URL="http://localhost:${port[$part]}" E2E_OIDC=1
  export E2E_MAIL_DIR="$work/mail-$part" E2E_PUSH_DIR="$work/push-$part" E2E_STATE=".auth/$part.json"
  E2E_SETUP_TOKEN="$(setup_token "$part")" || return 1
  if [[ "$part" = chromium-* ]]; then
    npx playwright test --project=chromium "${options[@]}"
  else
    "$engine" run --rm --network host --ipc=host -v "$root:/work$label" -v "$work:$work$label" -w /work/e2e \
      -e E2E_SETUP_TOKEN -e E2E_BASE_URL -e E2E_OIDC -e E2E_MAIL_DIR -e E2E_PUSH_DIR -e E2E_STATE \
      "mcr.microsoft.com/playwright:v$version-noble" npx playwright test --project=iphone-webkit "${options[@]}"
  fi
}

for part in "${parts[@]}"; do start_instance "$part"; done
declare -A job
for part in "${parts[@]}"; do
  run_tests "$part" "$@" > "$work/$part.txt" 2>&1 &
  job[$part]=$!
done
status=0
for part in "${parts[@]}"; do
  wait "${job[$part]}" || status=$?
  echo "== $part"; cat "$work/$part.txt"
done
exit "$status"
