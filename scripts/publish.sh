#!/usr/bin/env bash
# Publish the current clean main branch. Existing remote history must fast-forward.
set -eu
cd "$(git rev-parse --show-toplevel)"
gh_bin="${GH_BIN:-gh}"
"$gh_bin" auth status --hostname github.com
if [ "$(git branch --show-current)" != main ] || [ -n "$(git status --porcelain)" ]; then
  echo "Commit the intended changes on main before publishing." >&2
  exit 1
fi
if git remote | grep -qx origin; then
  repo=$("$gh_bin" repo view --json nameWithOwner --jq .nameWithOwner)
else
  owner=$("$gh_bin" api user --jq .login)
  repo="$owner/hudson-grid-analytics"
  if ! "$gh_bin" repo view "$repo" --json id >/dev/null 2>&1; then
    "$gh_bin" repo create "$repo" --public
  fi
  url=$("$gh_bin" repo view "$repo" --json url --jq .url)
  git remote add origin "$url.git"
fi
if [ "$("$gh_bin" repo view "$repo" --json visibility --jq .visibility)" != PUBLIC ]; then
  echo "Existing repository is private. Review its visibility in GitHub before publication." >&2
  exit 1
fi
"$gh_bin" auth setup-git --hostname github.com
git push -u origin main
"$gh_bin" repo edit "$repo" --description "Hudson Valley county outage analytics, storm scenarios and reproducible utility risk assessment." --add-topic python,data-analytics,machine-learning,energy,power-outages,streamlit,sql,gis,predictive-analytics,data-engineering,utility-analytics,power-bi
remote_sha=$("$gh_bin" api "repos/$repo/commits/main" --jq .sha)
test "$remote_sha" = "$(git rev-parse HEAD)"
"$gh_bin" repo view "$repo" --json url --jq .url
