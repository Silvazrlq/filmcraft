#!/usr/bin/env bash
# PASSO 3 — gera o pacote Arch x86_64 (.pkg.tar.zst) a partir da mesma árvore do passo 2.
# Empacota com bsdtar + zstd (sem makepkg). Saída: dist/<versão>/arch-x86_64/filmcraft-<versão>-1-x86_64.pkg.tar.zst (+ SHA256SUMS)
. "$(dirname "$0")/_comum.sh"
export LC_ALL=C
precisa bsdtar zstd gzip find awk sha256sum
verifica_insumos

PKGVER=$VERSION-1
DATA=${FILMCRAFT_BUILD_DATE:-$(date -u +%Y-%m-%d)}
STAGE=$ROOT/dist/work/arch/stage
SAIDA=$OUT/arch-x86_64
PKG=$SAIDA/filmcraft-${PKGVER}-x86_64.pkg.tar.zst

monta_arvore "$STAGE" "$DATA"
TAM=$(find "$STAGE/usr" -type f -printf '%s\n' | awk '{s+=$1} END {print s+0}')
cat > "$STAGE/.PKGINFO" <<INFO
pkgname = filmcraft
pkgbase = filmcraft
pkgver = $PKGVER
pkgdesc = Open-source, native video editor: edit video, color and sound.
url = https://getartcraft.com/apps/filmcraft
builddate = $(date -u +%s)
packager = Silvazrlq <Silvaz.ip@icloud.com>
size = $TAM
arch = x86_64
license = MIT
license = Apache-2.0
depends = glibc
depends = gcc-libs
depends = libxkbcommon
depends = vulkan-icd-loader
depends = alsa-lib
optdepends = wayland: suporte a Wayland
optdepends = libx11: suporte a X11
INFO

# .MTREE: lista de arquivos e hashes que o pacman confere na instalação.
(cd "$STAGE" && bsdtar -cf - --format=mtree --uid 0 --gid 0 --uname root --gname root \
  --options='!all,use-set,type,uid,gid,mode,time,size,sha256,link' .PKGINFO usr | gzip -n -9 > .MTREE)

mkdir -p "$SAIDA"
rm -f "$PKG" "$SAIDA/SHA256SUMS"
(cd "$STAGE" && bsdtar -cf - --format=gnutar --uid 0 --gid 0 --uname root --gname root \
  .PKGINFO .MTREE usr | zstd -q -19 -T0 -f -o "$PKG")
(cd "$SAIDA" && sha256sum "$(basename "$PKG")" > SHA256SUMS)
echo ">> Pacote: $PKG"
bsdtar -tf "$PKG" | head -8
