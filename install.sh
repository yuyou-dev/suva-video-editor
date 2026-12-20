#!/bin/sh
# Run from the student's project. The script may live in a separate checkout.
set -eu
client=
case "${2:-default}" in
  private) client=$(command -v gh) || { echo 'Private GitHub source requires gh' >&2; exit 1; } ;;
  default) ;;
  *) exit 1 ;;
esac
PATH=/usr/bin:/bin
export PATH
umask 077
version=2.0.1
manifest_sha=1102b60e2af0208d024d3160ccbe9b03a55a754aa124d6bace8d7ba8d7b5ab11
action=${1:-install}
case "$(uname -s):$(uname -m)" in
  Darwin:arm64) target=mac-arm64 ;;
  Darwin:x86_64) target=mac-x64 ;;
  *) echo 'SUVA requires macOS arm64 or x64. On Windows use install.ps1.' >&2; exit 1 ;;
esac
src=$(cd "$(dirname "$0")" && pwd -P)
tmp=$(mktemp -d "$PWD/.suva-setup.XXXXXXXX")
created=
cleanup() {
  if [ -n "$created" ] && [ ! -f "$created/.ready" ]; then /bin/rm -r "$created"; fi
  /bin/rm -r "$tmp"
}
trap cleanup EXIT
trap 'exit 1' INT TERM
fetch() {
  curl -q -fsSL --proto '=https' --retry 2 --connect-timeout 30 --max-time 300 "$1" -o "$2"
}
verify() {
  [ -f "$1" ] && [ ! -L "$1" ] && [ "$(shasum -a 256 < "$1" | cut -d' ' -f1)" = "$2" ] ||
    { echo "SUVA integrity check failed: $1" >&2; exit 1; }
}
base="https://raw.githubusercontent.com/yuyou-dev/suva-video-editor/v$version"
if [ -n "$client" ]; then
  src=$tmp
  for file in release.json install.py; do
    "$client" api --hostname github.com -H 'Accept: application/vnd.github.raw+json' \
      "repos/yuyou-dev/suva-video-editor/contents/$file?ref=v$version" > "$src/$file"
  done
elif [ ! -f "$src/release.json" ]; then
  src=$tmp
  fetch "$base/release.json" "$src/release.json"
  fetch "$base/install.py" "$src/install.py"
fi
verify "$src/release.json" "$manifest_sha"
get() { plutil -extract "$1" raw -o - "$src/release.json"; }
verify "$src/install.py" "$(get installer)"
runtime="$PWD/.suva-$target-$(get runtime)"
py="$runtime/python/bin/python3.12"
if mkdir "$runtime" 2>/dev/null; then
  created=$runtime
  fetch "$(get dependencies.$target.python.url)" "$tmp/runtime.tar.gz"
  verify "$tmp/runtime.tar.gz" "$(get dependencies.$target.python.sha256)"
  tar -xzf "$tmp/runtime.tar.gz" -C "$runtime"
else
  [ ! -L "$runtime" ] && [ -f "$runtime/.ready" ] || { echo 'Runtime directory conflict' >&2; exit 1; }
fi
verify "$py" "$(get dependencies.$target.python.binary)"
"$py" -IB -X utf8 "$src/install.py" "$target" "$action" "$tmp" "$client"
