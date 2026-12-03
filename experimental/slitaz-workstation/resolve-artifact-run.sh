#!/usr/bin/env bash
set -euo pipefail

repo="${1:?owner/repo required}"
branch="${2:?branch required}"
workflow_path="${3:?workflow path required}"
artifact_name="${4:?artifact name required}"
token="${GITHUB_TOKEN:?GITHUB_TOKEN with actions:read is required}"
api="${GITHUB_API_URL:-https://api.github.com}"
branch_q="$(jq -rn --arg value "$branch" '$value | @uri')"

headers=(-H "Authorization: Bearer $token" -H "Accept: application/vnd.github+json")
runs="$(curl -fsSL --retry 3 "${headers[@]}" "$api/repos/$repo/actions/runs?branch=$branch_q&per_page=50")"

while IFS= read -r run_id; do
  [[ -n "$run_id" ]] || continue
  artifacts="$(curl -fsSL --retry 3 "${headers[@]}" "$api/repos/$repo/actions/runs/$run_id/artifacts")"
  if jq -e --arg name "$artifact_name" '.artifacts[]? | select(.name == $name and .expired == false)' <<< "$artifacts" >/dev/null; then
    printf '%s\n' "$run_id"
    exit 0
  fi
done < <(jq -r --arg workflow "$workflow_path" '.workflow_runs[] | select(.path == $workflow) | .id' <<< "$runs")

echo "No unexpired artifact '$artifact_name' found in $repo@$branch ($workflow_path)." >&2
exit 1
