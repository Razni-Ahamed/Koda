#!/usr/bin/env bash
# Download a pinned Hugging Face revision listed in a manifest, resuming partial files, then verify LFS SHA-256.
# Usage: fetch_weights.sh <manifest> <destination directory>
# Manifest lines: "<sha256 or ->  <size>  <path>", header line "# <repo> @ <revision>".
set -euo pipefail
manifest=$1 dest=$2
read -r _ repo _ rev < <(head -n 1 "$manifest")
mkdir -p "$dest"
grep -v '^#' "$manifest" | while read -r sha size path; do
    file="$dest/$path"
    mkdir -p "$(dirname "$file")"
    if [ ! -f "$file" ] || [ "$(stat -c %s "$file")" != "$size" ]; then
        echo "fetch $path ($size bytes)"
        curl -sSfL --retry 5 --retry-delay 10 -C - -o "$file" "https://huggingface.co/$repo/resolve/$rev/$path"
    fi
    [ "$(stat -c %s "$file")" = "$size" ] || { echo "SIZE MISMATCH $path"; exit 1; }
    if [ "$sha" != "-" ]; then
        echo "$sha  $file" | sha256sum -c --quiet - || { echo "HASH MISMATCH $path"; exit 1; }
    fi
    echo "ok $path"
done
echo "ALL VERIFIED $repo@$rev"
