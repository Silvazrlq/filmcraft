#!/usr/bin/env bash
# Variáveis e checagens compartilhadas pelos 3 scripts. Não execute diretamente.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
SRC=${FILMCRAFT_SRC:-$ROOT/filmcraft-0.12.0}            # árvore do produto (branch port-0.12.0)
export CARGO_TARGET_DIR=${CARGO_TARGET_DIR:-$ROOT/target}
JOBS=${JOBS:-6}                                         # 6 cabe em 14 GB de RAM; suba se tiver mais memória
[ -f "$SRC/Cargo.toml" ] || { echo "Fonte não encontrada: $SRC (defina FILMCRAFT_SRC)" >&2; exit 2; }
VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' "$SRC/Cargo.toml" | head -1)
[ -n "$VERSION" ] || { echo "Não consegui ler a versão de $SRC/Cargo.toml" >&2; exit 2; }
INPUTS=$ROOT/dist/inputs/$VERSION-x86_64                # binários strip + whisper-cli
OUT=$ROOT/dist/$VERSION
WHISPER=${FILMCRAFT_WHISPER_CLI:-$ROOT/tools/worker-vulkan/build/bin/whisper-cli}
CACHE=$ROOT/dist/cache

precisa() { for c in "$@"; do command -v "$c" >/dev/null 2>&1 || { echo "Falta a ferramenta '$c'. Instale-a e rode de novo." >&2; exit 1; }; done; }

# Executa um comando sob o guarda de RAM (aborta a 95% do host), se ele existir.
com_guarda() {
  local guard=$ROOT/diagnostico/goal-20261016-gpu/ram_guard.py
  if [ -f "$guard" ] && command -v python3 >/dev/null 2>&1; then
    python3 "$guard" --limit-percent 95 --log-dir "$ROOT/dist/ram-runs" -- "$@"
  else
    "$@"
  fi
}
