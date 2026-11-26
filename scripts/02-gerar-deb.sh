#!/usr/bin/env bash
# PASSO 2 — gera o .deb amd64 a partir dos binários do passo 1 (mesma árvore do packaging/linux/package.sh).
# Saída: dist/<versão>/ubuntu-amd64/filmcraft_<versão>-1_amd64.deb (+ SHA256SUMS)
. "$(dirname "$0")/_comum.sh"
export LC_ALL=C
precisa dpkg-deb readelf du sed sort sha256sum
verifica_insumos

PKGVER=$VERSION-1
DATA=${FILMCRAFT_BUILD_DATE:-$(date -u +%Y-%m-%d)}
STAGE=$ROOT/dist/work/deb/stage
SAIDA=$OUT/ubuntu-amd64
DEB=$SAIDA/filmcraft_${PKGVER}_amd64.deb

monta_arvore "$STAGE" "$DATA"
mkdir -p "$STAGE/DEBIAN"
# Campos do nfpm.yaml; o piso de libc6 vem dos binários (o nfpm declara 2.35, mas o build exige mais).
cat > "$STAGE/DEBIAN/control" <<CTRL
Package: filmcraft
Version: $PKGVER
Architecture: amd64
Maintainer: Silvazrlq <Silvaz.ip@icloud.com>
Installed-Size: $(du -sk "$STAGE/usr" | cut -f1)
Section: video
Priority: optional
Homepage: https://getartcraft.com/apps/filmcraft
Depends: libc6 (>= $(piso_glibc)), libgcc-s1, libstdc++6 (>= 13), libgomp1, libxkbcommon0, libvulkan1 | libegl1, libasound2 | libasound2t64
Recommends: libwayland-client0, libx11-6, libx11-xcb1, libxcursor1, libxi6, libxrandr2, mesa-vulkan-drivers, xdg-desktop-portal
Description: Open-source, native video editor: edit video, color and sound.
 Timeline editing with source and program monitors, color grading and scopes,
 effects and keyframes, titles and captions, audio mixing with loudness meters,
 and export; GPU compositing (wgpu).
 Includes filmcraft-cli, a headless command runner, MCP server and exporter.
CTRL
# postinst e postrem usam o mesmo script (o nfpm faz assim).
install -m 0755 "$SRC/packaging/linux/postinst.sh" "$STAGE/DEBIAN/postinst"
install -m 0755 "$SRC/packaging/linux/postinst.sh" "$STAGE/DEBIAN/postrm"
(cd "$STAGE" && find usr -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums)

mkdir -p "$SAIDA"
rm -f "$DEB" "$SAIDA/SHA256SUMS"
dpkg-deb --root-owner-group --build "$STAGE" "$DEB"
(cd "$SAIDA" && sha256sum "$(basename "$DEB")" > SHA256SUMS)
echo ">> Pacote: $DEB"
dpkg-deb --info "$DEB" | sed -n '1,14p'
