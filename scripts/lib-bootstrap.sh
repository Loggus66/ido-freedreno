#!/usr/bin/env bash

BOOTSTRAP_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
BOOTSTRAP_DOWNLOADS="$BOOTSTRAP_ROOT/manifests/DOWNLOADS.json"

bootstrap_fields() {
  local key=$1
  shift
  python3 - "$BOOTSTRAP_DOWNLOADS" "$key" "$@" <<'PY'
import json
import sys
with open(sys.argv[1]) as stream:
    value = json.load(stream)[sys.argv[2]]
for field in sys.argv[3:]:
    print(value[field])
PY
}

bootstrap_fetch_archive() {
  local key=$1
  local url sha256 expected_size archive target
  mapfile -t fields < <(bootstrap_fields "$key" url sha256 size archive directory)
  url=${fields[0]}
  sha256=${fields[1]}
  expected_size=${fields[2]}
  archive=${fields[3]}
  target=${fields[4]}

  local destination="$BOOTSTRAP_ROOT/$target"
  local marker="$destination/.bootstrap-source-sha256"
  if [[ -f $marker ]] && [[ $(<"$marker") == "$sha256" ]]; then
    echo "$key: already present at $destination"
    return
  fi
  if [[ -e $destination ]]; then
    echo "$key: $destination exists without a matching bootstrap marker; move it aside explicitly" >&2
    return 1
  fi

  local cache="$BOOTSTRAP_ROOT/.cache/downloads"
  local partial="$cache/$archive.part"
  local complete="$cache/$archive"
  mkdir -p "$cache"
  if [[ -f $complete ]] && ! echo "$sha256  $complete" | sha256sum -c - >/dev/null 2>&1; then
    echo "$key: cached archive has the wrong hash: $complete" >&2
    return 1
  fi
  if [[ ! -f $complete ]]; then
    curl --fail --location --retry 3 --continue-at - --output "$partial" "$url"
    echo "$sha256  $partial" | sha256sum -c -
    local actual_size
    actual_size=$(stat -c %s "$partial")
    if [[ $actual_size -ne $expected_size ]]; then
      echo "$key: expected $expected_size bytes, got $actual_size" >&2
      return 1
    fi
    mv "$partial" "$complete"
  fi

  local staging="$BOOTSTRAP_ROOT/.cache/extract-$key"
  rm -rf "$staging"
  mkdir -p "$staging"
  case "$archive" in
    *.tar.xz) tar -xJf "$complete" -C "$staging" --strip-components=1 ;;
    *.tar.gz|*.tgz) tar -xzf "$complete" -C "$staging" --strip-components=1 ;;
    *.zip)
      unzip -q "$complete" -d "$staging"
      local entries=("$staging"/*)
      if [[ ${#entries[@]} -eq 1 && -d ${entries[0]} ]]; then
        local nested="$BOOTSTRAP_ROOT/.cache/extract-$key-nested"
        rm -rf "$nested"
        mv "${entries[0]}" "$nested"
        rm -rf "$staging"
        staging="$nested"
      fi
      ;;
    *) echo "$key: unsupported archive type: $archive" >&2; return 1 ;;
  esac

  mkdir -p "$(dirname "$destination")"
  mv "$staging" "$destination"
  printf '%s\n' "$sha256" >"$marker"
  echo "$key: installed at $destination"
}

bootstrap_fetch_git() {
  local key=$1
  mapfile -t fields < <(bootstrap_fields "$key" url tag commit directory)
  local url=${fields[0]} tag=${fields[1]} commit=${fields[2]} target=${fields[3]}
  local destination="$BOOTSTRAP_ROOT/$target"
  if [[ -d $destination/.git ]]; then
    local actual
    actual=$(git -C "$destination" rev-parse HEAD)
    if [[ $actual != "$commit" ]]; then
      echo "$key: expected $commit, found $actual in $destination" >&2
      return 1
    fi
    echo "$key: already present at $destination"
    return
  fi
  if [[ -e $destination ]]; then
    echo "$key: $destination exists but is not a Git checkout" >&2
    return 1
  fi
  mkdir -p "$(dirname "$destination")"
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$tag" "$url" "$destination"
  local actual
  actual=$(git -C "$destination" rev-parse HEAD)
  if [[ $actual != "$commit" ]]; then
    echo "$key: cloned tag resolved to unexpected commit $actual" >&2
    return 1
  fi
}

bootstrap_copy_input() {
  local relative=$1 target=$2
  local source="$BOOTSTRAP_ROOT/inputs/lineageos/$relative"
  local destination="$BOOTSTRAP_ROOT/$target"
  if [[ -e $destination ]]; then
    echo "$relative: work copy already exists at $destination"
    return
  fi
  mkdir -p "$(dirname "$destination")"
  cp -a "$source" "$destination"
}

bootstrap_apply_overlay() {
  local overlay=$1 destination=$2
  if [[ ! -d $BOOTSTRAP_ROOT/$overlay ]]; then
    return
  fi
  (cd "$BOOTSTRAP_ROOT/$overlay" && tar --exclude='./README.md' --exclude='./.gitkeep' -cf - .) | tar -C "$BOOTSTRAP_ROOT/$destination" -xf -
}
