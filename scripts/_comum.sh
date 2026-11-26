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

# Confere os insumos do passo 1 contra o SHA256SUMS dele.
verifica_insumos() {
  [ -x "$INPUTS/filmcraft" ] && [ -x "$INPUTS/filmcraft-cli" ] && [ -x "$INPUTS/whisper-cli" ] || { echo "Insumos ausentes em $INPUTS. Rode scripts/01-compilar.sh antes." >&2; exit 2; }
  (cd "$INPUTS" && sha256sum -c --quiet SHA256SUMS)
}

# Maior versão de glibc que os binários importam (piso real do pacote).
piso_glibc() {
  readelf -W --dyn-syms "$INPUTS/filmcraft" "$INPUTS/filmcraft-cli" "$INPUTS/whisper-cli" \
    | grep -o 'GLIBC_[0-9][0-9.]*' | sed 's/^GLIBC_//' | sort -uV | tail -1
}

# Monta a árvore FHS (usr/) em $1, como o packaging/linux/package.sh do upstream, com
# whisper-cli em /usr/lib/filmcraft (caminho que tools/voice-worker/transcription.py procura).
# $2 = data de build (metainfo). Usa $SRC para ícones, docs, desktop, mime e metainfo.
monta_arvore() {
  local stage=$1 data=$2 pl=$SRC/packaging/linux app=ai.storyteller.filmcraft f
  rm -rf "$stage"
  install -d "$stage/usr/bin" "$stage/usr/lib/filmcraft" "$stage/usr/share/applications" \
    "$stage/usr/share/mime/packages" "$stage/usr/share/metainfo" "$stage/usr/share/icons" \
    "$stage/usr/share/doc/filmcraft"
  install -m 0755 "$INPUTS/filmcraft" "$stage/usr/bin/filmcraft"
  install -m 0755 "$INPUTS/filmcraft-cli" "$stage/usr/bin/filmcraft-cli"
  install -m 0755 "$INPUTS/whisper-cli" "$stage/usr/lib/filmcraft/whisper-cli"
  install -m 0644 "$pl/$app.desktop" "$stage/usr/share/applications/$app.desktop"
  install -m 0644 "$pl/$app.mime.xml" "$stage/usr/share/mime/packages/$app.xml"
  sed -e "s/@VERSION@/$VERSION/g" -e "s/@DATE@/$data/g" "$pl/$app.metainfo.xml.in" \
    > "$stage/usr/share/metainfo/$app.metainfo.xml"
  chmod 0644 "$stage/usr/share/metainfo/$app.metainfo.xml"
  cp -R "$SRC/assets/app-icon/hicolor" "$stage/usr/share/icons/"
  chmod -R go-w "$stage/usr/share/icons"                # a cópia da árvore traz 664; o pacote fica 644
  for f in README.md LICENSE LICENSE-MIT LICENSE-APACHE COPYRIGHT NOTICE; do
    if [ -f "$SRC/$f" ]; then install -m 0644 "$SRC/$f" "$stage/usr/share/doc/filmcraft/"; fi
  done
  # Arquivo copyright exigido pelo Debian; o nfpm gera o mesmo no .deb.
  printf '%s\n' "Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/" \
    "Upstream-Name: FilmCraft" "Source: https://getartcraft.com/apps/filmcraft" \
    "Copyright: 2026 ArtCraft Team and the FilmCraft contributors" \
    "License: MIT OR Apache-2.0" > "$stage/usr/share/doc/filmcraft/copyright"
  chmod 0644 "$stage/usr/share/doc/filmcraft/copyright"
}
