#!/usr/bin/env bash
set -euo pipefail
phase="${1:?fex, wine or graphics}"
python3 recipes/ci/build1009.py prepare
python3 recipes/ci/build1009.py test-steps
case "$phase" in
  wine)
    brew install bison llvm lld
    export PATH="$(brew --prefix bison)/bin:$(brew --prefix llvm)/bin:$(brew --prefix lld)/bin:$PATH"
    ;;
  fex)
    brew list ninja >/dev/null 2>&1 || brew install ninja
    ;;
  graphics)
    brew list ninja >/dev/null 2>&1 || brew install ninja
    bash recipes/ci/build-llvm.sh build
    bash recipes/ci/build-llvm.sh verify
    mkdir -p bcd/toolchains
    mv llvm-cache/llvm-15-ios17-arm64/toolchains/* bcd/toolchains/
    if ! xcrun -sdk macosx metal --version >/dev/null 2>&1; then
      xcodebuild -downloadComponent MetalToolchain
    fi
    xcrun -sdk macosx metal --version
    ;;
  *) echo "Unexpected component $phase" >&2; exit 2 ;;
esac
python3 recipes/ci/build1009.py run "$phase"
python3 recipes/ci/build1009.py pack "$phase"
