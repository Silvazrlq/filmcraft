#!/usr/bin/env bash
# PASSO 2 — gera o .deb (Ubuntu/Debian amd64) a partir dos insumos do passo 1.
# Saída: dist/<versão>/ubuntu-amd64/x86_64/filmcraft-<versão>-1-linux-x86_64.deb (+ SHA256SUMS)
. "$(dirname "$0")/_comum.sh"
precisa readelf dpkg-deb rg sort
[ -x "$INPUTS/filmcraft" ] && [ -x "$INPUTS/filmcraft-cli" ] && [ -x "$INPUTS/whisper-cli" ] || { echo "Insumos ausentes em $INPUTS. Rode scripts/01-compilar.sh antes." >&2; exit 2; }

# build-deb.sh exige o .deb do libstdc++6 amd64 (o app o embute). Baixa do repositório Ubuntu se faltar.
STDLIB=${FILMCRAFT_LIBSTDCXX_DEB:-$(ls "$CACHE"/libstdc++6_*_amd64.deb 2>/dev/null | head -1 || true)}
if [ -z "$STDLIB" ]; then
  precisa apt-get
  mkdir -p "$CACHE"
  echo ">> Baixando libstdc++6 (amd64) para $CACHE"
  ( cd "$CACHE" && apt-get download libstdc++6:amd64 )
  STDLIB=$(ls "$CACHE"/libstdc++6_*_amd64.deb | head -1)
fi

mkdir -p "$OUT/ubuntu-amd64"
echo ">> Gerando .deb $VERSION-1"
LC_ALL=C env \
  CARGO_TARGET_DIR="$CARGO_TARGET_DIR" \
  FILMCRAFT_DEB_ARCHES=x86_64 \
  FILMCRAFT_PACKAGE_VERSION="$VERSION-1" \
  FILMCRAFT_BIN_DIR_X86_64="$INPUTS" \
  FILMCRAFT_WHISPER_CLI_X86_64="$INPUTS/whisper-cli" \
  FILMCRAFT_LIBSTDCXX_DEB_X86_64="$STDLIB" \
  FILMCRAFT_VOICE_WORKER_DIR="$ROOT/tools/voice-worker" \
  FILMCRAFT_WHISPER_SOURCE_DIR="$ROOT/tools/worker-vulkan" \
  FILMCRAFT_DEB_WORK="$ROOT/dist/work/deb" \
  FILMCRAFT_DEB_DIR="$OUT/ubuntu-amd64" \
  bash "$SRC/packaging/linux/build-deb.sh"

DEB=$(ls "$OUT"/ubuntu-amd64/x86_64/*.deb | head -1)
echo ">> Verificando"; dpkg-deb --info "$DEB" | sed -n '1,12p'
echo ">> Pacote: $DEB"
echo ">> Instalar: sudo apt install \"$DEB\""
