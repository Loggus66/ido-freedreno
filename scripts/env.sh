#!/usr/bin/env bash

BOOTSTRAP_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export BOOTSTRAP_ROOT

if [[ -d $BOOTSTRAP_ROOT/.tools/node/bin ]]; then
  export PATH="$BOOTSTRAP_ROOT/.tools/node/bin:$PATH"
fi
if [[ -d $BOOTSTRAP_ROOT/.tools/rea/node_modules/.bin ]]; then
  export PATH="$BOOTSTRAP_ROOT/.tools/rea/node_modules/.bin:$PATH"
fi
if [[ -d $BOOTSTRAP_ROOT/.tools/rizin/bin ]]; then
  export PATH="$BOOTSTRAP_ROOT/.tools/rizin/bin:$PATH"
  export REA_RIZIN_COMMAND="$BOOTSTRAP_ROOT/.tools/rizin/bin/rizin"
fi
if [[ -d $BOOTSTRAP_ROOT/.tools/jdk ]]; then
  export JAVA_HOME="$BOOTSTRAP_ROOT/.tools/jdk"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
if [[ -d $BOOTSTRAP_ROOT/.tools/ghidra ]]; then
  export GHIDRA_INSTALL_DIR="$BOOTSTRAP_ROOT/.tools/ghidra"
fi
export REA_GHIDRA_CHECKPOINT_DIR="$BOOTSTRAP_ROOT/work/rea/ghidra-checkpoints"
export PATH="$BOOTSTRAP_ROOT/scripts:$PATH"
