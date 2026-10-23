#!/usr/bin/env bash
# PASSO 1 — compila o FilmCraft (GUI + CLI) em release e prepara os insumos dos pacotes.
# Uso: scripts/01-compilar.sh        (variáveis opcionais: JOBS=8, FILMCRAFT_SRC=..., CARGO_TARGET_DIR=...)
. "$(dirname "$0")/_comum.sh"
precisa cargo strip sha256sum
[ -f "$WHISPER" ] || { echo "whisper-cli não encontrado em $WHISPER (defina FILMCRAFT_WHISPER_CLI)" >&2; exit 2; }

echo ">> Compilando FilmCraft $VERSION em release (jobs=$JOBS, target=$CARGO_TARGET_DIR)"
# lld só é usado se estiver instalado (acelera o link); sem ele, o linker padrão serve.
if command -v ld.lld >/dev/null 2>&1; then export RUSTFLAGS="${RUSTFLAGS:-} -C link-arg=-fuse-ld=lld"; fi
com_guarda nice -n 5 cargo build --release --locked --manifest-path "$SRC/Cargo.toml" -p filmcraft -p filmcraft-cli -j "$JOBS"

echo ">> Preparando insumos em $INPUTS"
mkdir -p "$INPUTS"
for b in filmcraft filmcraft-cli; do
  strip --strip-unneeded -o "$INPUTS/$b" "$CARGO_TARGET_DIR/release/$b"
  chmod 0755 "$INPUTS/$b"
done
install -m 0755 "$WHISPER" "$INPUTS/whisper-cli"
( cd "$INPUTS" && sha256sum filmcraft filmcraft-cli whisper-cli | tee SHA256SUMS )
echo ">> Pronto. Próximos passos: scripts/02-gerar-deb.sh e scripts/03-gerar-arch.sh"
