#!/usr/bin/env bash
# PASSO 3 — gera o pacote Arch Linux (.pkg.tar.zst, x86_64) a partir dos insumos do passo 1.
# Saída: dist/<versão>/arch-x86_64/filmcraft-<versão>-1-x86_64.pkg.tar.zst (+ SHA256SUMS)
. "$(dirname "$0")/_comum.sh"
precisa readelf dpkg-deb rg sort bsdtar gzip zstd sha256sum
[ -x "$INPUTS/filmcraft" ] && [ -x "$INPUTS/filmcraft-cli" ] && [ -x "$INPUTS/whisper-cli" ] || { echo "Insumos ausentes em $INPUTS. Rode scripts/01-compilar.sh antes." >&2; exit 2; }

STDLIB=${FILMCRAFT_LIBSTDCXX_DEB:-$(ls "$CACHE"/libstdc++6_*_amd64.deb 2>/dev/null | head -1 || true)}
if [ -z "$STDLIB" ]; then
  precisa apt-get
  mkdir -p "$CACHE"; ( cd "$CACHE" && apt-get download libstdc++6:amd64 )
  STDLIB=$(ls "$CACHE"/libstdc++6_*_amd64.deb | head -1)
fi

# O helper exige que a pasta de saída NÃO exista (ele a cria de forma atômica): apaga a de uma execução anterior.
rm -rf "$OUT/arch-x86_64" "$ROOT/dist/work/deb-para-arch"
mkdir -p "$OUT" "$ROOT/dist/work/deb-para-arch"
echo ">> Gerando pacote Arch $VERSION-1 (o helper monta a árvore usr/ e empacota)"
LC_ALL=C env \
  CARGO_TARGET_DIR="$CARGO_TARGET_DIR" \
  FILMCRAFT_DEB_ARCHES=x86_64 \
  FILMCRAFT_PACKAGE_VERSION="$VERSION-1" \
  FILMCRAFT_ARCH_PACKAGE_VERSION="$VERSION-1" \
  FILMCRAFT_BIN_DIR_X86_64="$INPUTS" \
  FILMCRAFT_WHISPER_CLI_X86_64="$INPUTS/whisper-cli" \
  FILMCRAFT_LIBSTDCXX_DEB_X86_64="$STDLIB" \
  FILMCRAFT_VOICE_WORKER_DIR="$ROOT/tools/voice-worker" \
  FILMCRAFT_WHISPER_SOURCE_DIR="$ROOT/tools/worker-vulkan" \
  FILMCRAFT_DEB_WORK="$ROOT/dist/work/arch" \
  FILMCRAFT_DEB_DIR="$ROOT/dist/work/deb-para-arch" \
  FILMCRAFT_ARCH_PACKAGE_DIR="$OUT/arch-x86_64" \
  bash "$SRC/packaging/linux/build-deb.sh"

PKG=$(ls "$OUT"/arch-x86_64/*.pkg.tar.zst | head -1)
echo ">> Verificando conteúdo"; bsdtar -tf "$PKG" | head -8
echo ">> Pacote: $PKG"
echo ">> Instalar no Arch: sudo pacman -U \"$PKG\""
