#!/usr/bin/env bash
set -Eeuo pipefail

root=/home/silvaz/FilmCraftV
src=$root/filmcraft-0.9.0
target=$root/diagnostico/goal-20261017-resident/x86-cargo-target
lock=/tmp/filmcraft-0.9-local-build.lock
guard=$root/diagnostico/goal-20261016-gpu/ram_guard.py
stdlib=$root/diagnostico/goal-20261017-resident/arm64-toolchain/apt/cache/archives/libstdc++6_14.2.0-4ubuntu2~24.04.1_amd64.deb
status=0

finish() {
    status=$?
    if (( status == 0 )); then echo; echo 'Build e pacote amd64 concluídos.'
    else echo; echo "Build interrompido ou falhou (código $status). Consulte as mensagens acima."; fi
    read -r -p 'Pressione Enter para fechar este terminal... ' _ || true
    exit "$status"
}
trap finish EXIT

mkdir -p "$root/dist/0.9.0-local1"
exec 9>"$lock"
flock 9
echo 'Aguardando compilação ativa deste projeto terminar...'
while rtk proxy ps -eo args= | rtk rg -q '(cargo|rustc).*(filmcraft-0\.9\.0|x86-cargo-target)'; do sleep 5; done

cd "$src"
export CARGO_TARGET_DIR="$target" CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0
export CARGO_PROFILE_RELEASE_DEBUG=0 CARGO_PROFILE_RELEASE_INCREMENTAL=false
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=256
export CARGO_PROFILE_RELEASE_PACKAGE_FILMCRAFT_ENGINE_CODEGEN_UNITS=256
export FILMCRAFT_VERSION=0.9.0 FILMCRAFT_PACKAGE_VERSION=0.9.0-1+local1
export FILMCRAFT_DEB_ARCHES=x86_64
export FILMCRAFT_BIN_DIR_X86_64="$target/release"
export FILMCRAFT_WHISPER_CLI_X86_64="$root/worker-vulkan/build/bin/whisper-cli"
export FILMCRAFT_LIBSTDCXX_DEB_X86_64="$stdlib"
export FILMCRAFT_VOICE_WORKER_DIR="$root/voice-worker"
export FILMCRAFT_WHISPER_SOURCE_DIR="$root/worker-vulkan"
export FILMCRAFT_DEB_DIR="$root/dist/0.9.0-local1"
export FILMCRAFT_DEB_WORK="$target/deb-local1"

rtk python3 "$guard" --log-dir "$root/diagnostico/goal-20261018-release09" -- \
    rtk proxy cargo build --manifest-path "$src/Cargo.toml" --locked --release -j1 -p filmcraft -p filmcraft-cli
rtk bash "$src/packaging/linux/build-deb.sh"
