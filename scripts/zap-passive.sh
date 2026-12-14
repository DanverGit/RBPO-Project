#!/usr/bin/env bash
set -euo pipefail

reports_dir=${1:?Provide a report directory}
compose_network=${COMPOSE_PROJECT_NAME:?Set the Compose project name}_default
target=http://api:8080
zap_image=zaproxy/zap-stable:2.17.1
context=CinemaBooking
mkdir -p "$reports_dir"

zap_key=$(openssl rand -hex 32)
zap_container=$(docker run --detach --rm \
  --network "$compose_network" --publish 127.0.0.1::8080 \
  "$zap_image" zap.sh -daemon -host 0.0.0.0 -port 8080 \
  -config "api.key=$zap_key")
trap 'docker stop "$zap_container" >/dev/null || true' EXIT
proxy_url="http://$(docker port "$zap_container" 8080/tcp)"

zap_api() {
  local endpoint=$1
  shift
  # The host port is for proxy traffic. ZAP recognises API calls on its own listening port.
  docker exec "$zap_container" curl --noproxy '*' --fail --silent --show-error --max-time 10 --get \
    --header "X-ZAP-API-Key: $zap_key" "http://127.0.0.1:8080/JSON/$endpoint/" "$@"
}

zap_api core/view/version --retry 25 --retry-all-errors --retry-delay 2 --retry-max-time 75 \
  | jq -e 'select(.version | type == "string")' > "$reports_dir/zap-version.json"
docker inspect --format '{{.Image}}' "$zap_container" > "$reports_dir/zap-image-id.txt"
zap_api context/action/newContext --data-urlencode "contextName=$context" \
  | jq -e '.contextId' >/dev/null
zap_api context/action/includeInContext --data-urlencode "contextName=$context" \
  --data-urlencode "regex=$target/.*" | jq -e '.Result == "OK"' >/dev/null
zap_api pscan/action/setScanOnlyInScope --data-urlencode 'onlyInScope=true' \
  | jq -e '.Result == "OK"' >/dev/null

zap_api pscan/view/scanners \
  | jq -e 'select(.scanners | any((.enabled | tostring) == "true"))' \
  > "$reports_dir/zap-passive-rules.json"

# Only ordinary smoke traffic goes through the proxy. The Keycloak token endpoint stays direct.
smoke_status=0
API="$target" SMOKE_API_PROXY="$proxy_url" \
  python3 scripts/smoke.py --observations "$reports_dir/smoke-http.jsonl" 2>&1 \
  | tee "$reports_dir/smoke.log" || smoke_status=$?

deadline=$((SECONDS + 90))
until [[ $(zap_api pscan/view/recordsToScan | jq -er '.recordsToScan | tonumber') == 0 ]]; do
  if (( SECONDS >= deadline )); then
    echo 'Timed out waiting for the ZAP passive queue' >&2
    exit 1
  fi
  sleep 2
done

# Keep tool results without response bodies, query strings, cookies, or alert evidence values.
zap_api alert/view/alerts --data-urlencode "baseurl=$target" \
  | jq -e --arg target "$target" '{ mode: "passive", target: $target, alerts: [
      .alerts[] | {
        rule: .pluginId, alert, risk, confidence, method,
        path: (.url | ltrimstr($target) | split("?")[0] | split("#")[0])
      }
    ] }' > "$reports_dir/zap-passive.json"

zap_api core/view/urls --data-urlencode "baseurl=$target" \
  | jq -e --arg target "$target" '.urls | map(split("?")[0]) | {
      observed_url_count: length,
      viewer_path_observed: any(. == ($target + "/bookings/my")),
      staff_path_observed: any(. == ($target + "/staff/bookings"))
    }' > "$reports_dir/zap-observed.json"
python3 scripts/passive_dast.py --input "$reports_dir/smoke-http.jsonl" \
  --output "$reports_dir/dast-coverage.json"

jq -e '.viewer_path_observed and .staff_path_observed' "$reports_dir/zap-observed.json" >/dev/null
exit "$smoke_status"
