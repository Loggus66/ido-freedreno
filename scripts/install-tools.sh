#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib-bootstrap.sh"

if [[ $(uname -m) != x86_64 ]]; then
  echo "the pinned Node.js, JDK, and official Ghidra archives target Linux x86_64; see docs/ENVIRONMENT.md for other hosts" >&2
  exit 1
fi

want_rea=0
want_ghidra=0
want_rizin=0
want_node=0
if [[ $# -eq 0 ]]; then
  set -- --all
fi
for argument in "$@"; do
  case "$argument" in
    --all) want_rea=1; want_ghidra=1; want_rizin=1 ;;
    --rea) want_rea=1 ;;
    --ghidra) want_ghidra=1 ;;
    --rizin) want_rizin=1 ;;
    --node) want_node=1 ;;
    *) echo "unknown option: $argument" >&2; exit 2 ;;
  esac
done

if [[ $want_rea -eq 1 || $want_node -eq 1 ]]; then
  bootstrap_fetch_archive node
fi

if [[ $want_rea -eq 1 ]]; then
  export PATH="$BOOTSTRAP_ROOT/.tools/node/bin:$PATH"
  rea_prefix="$BOOTSTRAP_ROOT/.tools/rea"
  if [[ -f $rea_prefix/node_modules/rea-agents/package.json ]] && [[ $(node -p "require('$rea_prefix/node_modules/rea-agents/package.json').version") == 7.1.0 ]]; then
    echo "REA 7.1.0 is already installed"
  else
    mkdir -p "$rea_prefix"
    npm install --prefix "$rea_prefix" --no-audit --no-fund --save-exact rea-agents@7.1.0
  fi
  "$rea_prefix/node_modules/.bin/rea" --version
fi

if [[ $want_ghidra -eq 1 ]]; then
  bootstrap_fetch_archive jdk
  bootstrap_fetch_archive ghidra
  export JAVA_HOME="$BOOTSTRAP_ROOT/.tools/jdk"
  export GHIDRA_INSTALL_DIR="$BOOTSTRAP_ROOT/.tools/ghidra"
  "$JAVA_HOME/bin/java" -version
  "$GHIDRA_INSTALL_DIR/support/analyzeHeadless" 2>&1 | head -n 8 || true
fi

if [[ $want_rizin -eq 1 ]]; then
  if [[ -x $BOOTSTRAP_ROOT/.tools/rizin/bin/rizin ]]; then
    echo "Rizin is already installed"
  else
    for command in git meson ninja cc pkg-config; do
      command -v "$command" >/dev/null || { echo "missing Rizin build dependency: $command" >&2; exit 1; }
    done
    mapfile -t fields < <(bootstrap_fields rizin url tag commit source_directory prefix)
    rizin_source="$BOOTSTRAP_ROOT/${fields[3]}"
    rizin_prefix="$BOOTSTRAP_ROOT/${fields[4]}"
    if [[ ! -d $rizin_source/.git ]]; then
      mkdir -p "$(dirname "$rizin_source")"
      git -c advice.detachedHead=false clone --quiet --depth 1 --branch "${fields[1]}" "${fields[0]}" "$rizin_source"
    fi
    actual=$(git -C "$rizin_source" rev-parse HEAD)
    [[ $actual == "${fields[2]}" ]] || { echo "Rizin commit mismatch: $actual" >&2; exit 1; }
    if [[ -f $BOOTSTRAP_ROOT/.tools/build/rizin/meson-private/coredata.dat ]]; then
      meson setup --reconfigure "$BOOTSTRAP_ROOT/.tools/build/rizin" "$rizin_source" \
        --prefix "$rizin_prefix" --buildtype release
    else
      meson setup "$BOOTSTRAP_ROOT/.tools/build/rizin" "$rizin_source" \
        --prefix "$rizin_prefix" --buildtype release
    fi
    ninja -C "$BOOTSTRAP_ROOT/.tools/build/rizin" -j"${JOBS:-4}"
    ninja -C "$BOOTSTRAP_ROOT/.tools/build/rizin" -j"${JOBS:-4}" install
  fi
  "$BOOTSTRAP_ROOT/.tools/rizin/bin/rizin" -v | head -n 2
fi

echo "run 'source scripts/env.sh', then follow docs/ENVIRONMENT.md for REA registration and doctor checks"
