#!/usr/bin/env bash
# Prepare a new-plugin branch from a release tag or the reviewed index. Never commit or push.
set -euo pipefail

if [[ $# != 2 || -z ${VALIDATOR:-} ]]; then
  echo "Usage: VALIDATOR=/path/to/validate-plugins.py scripts/store-branch.sh <vX.Y.Z|--staged> <new-directory>" >&2
  exit 2
fi

root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
target=$(realpath -m "$2")
if [[ -e "$target" || -L "$target" ]]; then
  echo "Choose a new checkout path." >&2
  exit 1
fi
if [[ $1 == --staged ]]; then
  tree=$(git -C "$root" write-tree)
elif [[ $1 =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  tree=$(git -C "$root" rev-parse --verify "refs/tags/$1^{tree}")
else
  echo "Expected a release tag or --staged." >&2
  exit 2
fi
version=$(git -C "$root" show "$tree:airplay/plugin.toml" | sed -nE 's/^version = "([0-9]+\.[0-9]+\.[0-9]+)"$/\1/p')
[[ -n "$version" && ( $1 == --staged || $1 == "v$version" ) ]] || exit 1
if git -C "$root" ls-tree -r "$tree" airplay | grep -E '^(120000|160000) '; then
  echo "Refusing to ship links or submodules." >&2
  exit 1
fi

git clone --filter=blob:none --depth=1 --sparse --single-branch --branch main --origin upstream \
  https://github.com/noctalia-dev/community-plugins.git "$target"
git -C "$target" remote add origin git@github.com:AshmitW/community-plugins.git
if git -C "$target" cat-file -e HEAD:airplay 2>/dev/null; then
  echo "AirPlay already exists upstream. Review before updating." >&2
  exit 1
fi
git -C "$target" switch -c "airplay-$version"
git -C "$target" sparse-checkout set airplay
git -C "$root" archive "$tree" airplay | tar -x -C "$target"
git -C "$target" add -- airplay
git -C "$target" diff --cached --check
git -C "$target" diff --cached --quiet -- . ':(exclude)airplay/**' || exit 1
git -C "$target" diff --cached --stat
noctalia plugins lint "$target/airplay"
"${VALIDATOR_PYTHON:-python3}" "$VALIDATOR" --profile community --root "$target"
