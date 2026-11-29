#!/bin/sh
# Put the Mihomo rule-sets on their own branch, one commit with no history, so
# each file has a stable URL for a rule provider (raw.githubusercontent.com,
# jsDelivr). Everything else is in the releases.
#   tools/publish-branch.sh dist release
set -eu
dist=${1:?dist}; branch=${2:?branch}
tree=$(mktemp -d)
for variant in lite standard full; do
  mkdir -p "$tree/$variant"
  cp -r "$dist/$variant/mihomo" "$tree/$variant/mihomo"
done
cp LICENSE-LISTS "$tree/"
cd "$tree"
git init -q -b "$branch"
git add -A
git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -q -m "Lists of $(date -u +%Y-%m-%d)"
git push -q --force "https://x-access-token:$GH_TOKEN@github.com/$GITHUB_REPOSITORY.git" "$branch"
