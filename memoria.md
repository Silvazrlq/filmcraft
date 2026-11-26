# Memória operacional do FilmCraftV

Atualizado em 30/10/2026. Consolidado a partir de memoria.md, RETOMADA.md, PLAN.md, PLANO-CODERABBIT.md, RESPOSTAS-CODERABBIT.md e PROMPT-CONTINUAR.md (originais em `diagnostico/archive-obsoletos/`). O topo é o estado vigente.

## Regras vigentes
- pt-BR, respostas curtas; `rtk` antes de todo comando de shell; CAVEMAN compact e PONYTAIL.
- Subagentes SOMENTE Haiku (até 10), um worktree isolado por agente; o orquestrador integra, decide e revisa. Haiku não consegue gravar `.md` (o harness bloqueia): quem grava é o orquestrador.
- Um cargo por vez, via `diagnostico/cargo-fast.sh` (ram_guard 95%, `CARGO_INCREMENTAL=0`, target compartilhado). Testes com `TEST_THREADS=1` quando houver MemoryPressure.
- Nunca `pgrep -f` com o texto do próprio comando (uma espera de 1 h aconteceu em 22/10). Esperar por PID.
- Commits: autor `Silvazrlq <Silvaz.ip@icloud.com>`, SEM trailer nem atribuição de IA. Crédito só `@Silvazrlq`.
- Entregas: UM `.deb` Ubuntu amd64 e UM `.pkg.tar.zst` Arch x86_64. Nunca aarch64.
- Export: GPU/VA-API falha fechado. Sem fallback silencioso para CPU. Sem FFmpeg no produto (FFmpeg só como oráculo de teste).
- Push, PR e merge só com ordem explícita do usuário. Force-push só quando ele pedir por escrito (caso 30/10: squash da `integration/release` do fork).
- Crédito de PR: só @Silvazrlq.
- Porte 0.18.0: seguir `PLANO-0.18.0-GPU-EXPORT.md` (obrigatório, ver `CLAUDE.md` do projeto).
- Preservar `dist-test/`, fixtures, `upstream/` (`.git` comum dos worktrees) e worktrees com trabalho não commitado.

## Retomada porte 0.18.0 (08/11/2026, pausado pelo usuário)
- Worktree `worktrees/release-0.18.0`, branch `release/0.18.0-gpu-export`. Plano: `PLANO-0.18.0-GPU-EXPORT.md`. Nada foi enviado por push.
- Verificado: `cargo check` e `clippy --workspace --all-targets -D warnings` limpos, fmt aplicado.
- Não verificado: `cargo test --workspace` foi interrompido ainda compilando, antes de qualquer teste rodar.
- Falta, nesta ordem: testes workspace; build release; Fase 5 na AMD (play/pause/scrub, H.264 e H.265 com `drm-engine-enc`, CPU, falha forçada); revisão do diff; `scripts/02-gerar-deb.sh` e `scripts/03-gerar-arch.sh`; relatório com comandos de push.
- Lacunas: 37 efeitos e 5 transições (cube_spin, flip_over, fold_motion, morph_cut, film_dissolve) sem rota GPU, caem em CPU na prévia e no Auto. Teste de inventário T1 não criado. Item CodeRabbit não confirmado.
- Compilar com menos de ~5 GB disponíveis faz `limite80.sh` recusar (rc=75): fechar programas antes.

## Estado atual (30/10/2026)
- Upstream `storytold/filmcraft`: v0.12.0 publicada em 23/10 (tag `274c4cf8`); v0.14.0 publicada depois. Fonte da 0.14.0 em `/home/silvaz/FilmCraftV/filmcraft-0.14.0.tar.gz`.
- Produto 0.12.0: worktree `filmcraft-0.12.0`, branch `port-0.12.0`. Pacotes em `dist/0.12.0/`.
- Fork `Silvazrlq/filmcraft`: branch `integration/release` (versão 0.13.0, PR storytold#3112). Plano de merge com 0.14.0: `/mnt/project-files/planos/merge-0.14.0-plano.md`. Nada executado; aguardando ordem "começar".
- Acesso GitHub: este projeto só lê `Silvazrlq/filmcraft`. Histórico do upstream exige liberação de `storytold/filmcraft`.

## Armadilhas (não repetir)
- `fx.wgsl` roteia por faixa de opcode (64..=75 spatial, 96..=106 e 109 procedural). Opcode fora da faixa passa a imagem direto, sem erro.
- `ram_guard` define o teto do cgroup pela RAM livre no início. Com release, o cgroup estrangula o rustc. Correção: `systemctl --user set-property --runtime filmcraft-ram-guard-<pid>.scope MemoryHigh=7500M MemoryMax=8000M`. Use JOBS 6–8.
- `test --release --workspace` tem 228 alvos (~2 h). Rodar por último.
- `xtask` precisa rodar de dentro do workspace. `xtask wasm` chama `rustup`; não atualizar toolchain durante build.
- Em scripts, após `cd`, usar caminhos ABSOLUTOS de log.
- `build-deb.sh` exige `LC_ALL=C` (readelf em pt_BR quebra o script).
- Disco: quando cair abaixo de 8 GiB, liberar caches regeneráveis sem perguntar. `rm -rf` de pasta do workspace pode ser bloqueado pelo harness.

## Pendências
- 0.12: Fase 6 limpa no binário final (`matrix.sh`, `BENCH_N=3 bench.sh`, `negative.sh`); gates completos (`cargo xtask ci`, `test --workspace`, `test --release --workspace`); TODO(evidence) em `REPORT-0.12.0.md`; teste de instalação real dos pacotes (nunca feito).
- PR local `pr/amd-gpu-resident-export-0.12.0`: `cargo check --locked --all-targets` commit a commit. Risco alto de conflito com PR #1256 do upstream.
- 0.14.0: merge conforme o plano. Maior risco: egui 0.37, docking e ComboBox novos na UI; `gpufx` dividido em 8 arquivos; `transitions/` e `vfx/` com layout diferente do upstream.
- Graphify da versão atual (regenerar após mudanças).

## Limitações declaradas
- Só AMD RENOIR testado. Sem NVIDIA e sem HEVC Main10/NVENC.
- 44→41 efeitos e 26+4 transições falham fechado (sem rota GPU). 2 mensagens de erro da UI ainda em inglês.
- CBR −9,7% numa amostra de 3 s. Chroma U/V 32–35 dB sem explicação.
- Tolerância VR chromatic 1,5e-2 sem prova definitiva.

## Organização das pastas (`/home/silvaz/FilmCraftV`)
- Manter: `.git/`, `upstream/`, `worktrees/`, `filmcraft-0.12.0/`, `dist-0.13.0/`, `dist-test/`, `docs/`, `scripts/`, `tools/`, `diagnostico/`, `target/` (só apagar se o usuário decidir), `filmcraft-0.14.0.tar.gz`, `README.md`.
- Arquivado em 30/10 em `diagnostico/archive-obsoletos/`: memória antiga completa, RETOMADA, PLAN, PLANO-CODERABBIT, RESPOSTAS-CODERABBIT, PROMPT-CONTINUAR.
- `worktrees/*.log`: logs de gates de 22–23/10. Mantidos como evidência; conclusões estão neste arquivo.

## 16/11/2026 — 0.20.1 GPU export fechado
- Branch `release/0.20.1-gpu-export` (worktree release-0.18.0), sem push. Pacotes: dist/0.20.1/ubuntu-amd64/filmcraft_0.20.1-1_amd64.deb e dist/0.20.1/arch-x86_64/filmcraft-0.20.1-1-x86_64.pkg.tar.zst.
- Fase 5/6/7 feitas; H.265 AMD via resident; prévias Enter na GPU; áudio ok com bufferSize 2048 e backend gpu.
- Pendentes: app reverte prefs ao fechar; prévia ao vivo pesada pisca; áudio de fonte web no export resident.
- 17/11/2026: transcrição na GPU AMD: whisper-cli (Vulkan) + ggml-large-v3-turbo, greedy (-bs 1). Vídeo pt de 1min53s: 35,6 s pelo app, 261 palavras. Commit 9c58ff01 (sem push). large-v3 apagado a pedido. Teto subiu para 90% (limite80.sh). Modelo NÃO vai no pacote: fica em ~/.local/share/filmcraft/models/whisper-large-v3-turbo/.
