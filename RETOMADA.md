# RETOMADA — FilmCraftV (para Claude ou Codex)

## Atualização ativa — 23/10/2026

### CHECKPOINT solicitado aos5% — cota consultada96% usada /4% restante

Checkpoint concreto salvo em `diagnostico/retomada-20261023/checkpoint-96.json`, backup de todos os diffs rastreados em `integration-96.patch` e três fontes novas em `integration-untracked-96.tar.gz` (hashes no manifesto). Sem commit de customizações enquanto faltam gates. Não recuperar por reset/checkout: a canonical0.11 está com trabalho válido não commitado.

**Export físico da demo pesada PASSOU**: `demo-heavy.fcproj`,642quadros1920×1080 a24000/1001, seis Gaussianblur25,quatro transições originais,Lumetri/drop_shadow preservados.642frames H.264 codificados em hardware; nenhum fallback/software decode.35,687s de export. AAC48kHzestéreo; arquivo44.867.861bytes, vídeo26,77675s. `demo-heavy-after2.stdout` confirmajob/perf, `demo-after-probe.json` confirma642quadros/BT709limited, `demo-after-decode.log` vazio apósFFmpeg -xerror/-err_detect explode. Amostras visuais inspecionadas em `demo-contact.png`, sem corrupção observada nos quadros amostrados. Não confundir com testeGUI/playback da timeline, ainda pendente.

Última correção necessária ao teste físico: a viewRgba8UnormSrgb deve limitar`usage=TEXTURE_BINDING`; herdarSTORAGE_BINDING geravaerro de validação. Corrigido emGPUlib.rs, CLIrecompilado(`build-demo-view-cli.log`). Quarentena pós-submit também corrigida. Teste físico concluído; nenhum processo de export desse teste permanece ativo.

Próximo passo exato: gates integrados de0.11 via`diagnostico/cargo-fast.sh` com`--manifest-path /home/silvaz/FilmCraftV/filmcraft-0.11.0/Cargo.toml`: fmt/clippyworkspacealltargets/testworkspace/xtask. Depois criar commitsverdes das customizações, mudarvendor0.12 para`port-0.12.0` e merge3vias de`port-0.11.0`, preservandooficial0.12 e alteraçãoTokiosignal noCargo.lock. Repetirgates afetados,buildrelease GUI+CLI e pacotesUbuntuamd64/Archx86_64. PreviewGUI GPUdemo segue semaceitação e rotaordinarymaterializationaindafechada; nãohabilitarCPUfallbackparaocultar.

Atualização póscheckpoint: **Clippy integrado workspace/all-targets/-Dwarnings PASS**, log `clippy-integrated.log`(1m09s); fmt aplicado. Iniciada suíte`test --locked --offline --manifest-path /home/silvaz/FilmCraftV/filmcraft-0.11.0/Cargo.toml --workspace --no-fail-fast` em `test-workspace-integrated.log` (sessão retornada na conversa, conferirPIDreal). Ainda não há resultado final dessa suíte. Rodar somenteumCargo porvez. Paraxtask,pacotechama`xtask`: usar`cargo-fast.sh run --locked --offline --manifest-path .../Cargo.toml -p xtask -- layers`(depoisassets/wasm), poiswrapperexecutanaraizealiaslocalpodenãoserdescoberto.

O estado de 22/10 abaixo foi retomado. Leia primeiro `diagnostico/retomada-20261023/progress.md` e o topo de `memoria.md`. Canonical `filmcraft-0.11.0` contém WIP não commitado dos cinco worktrees, integração da Demo GPU e correções de UI/CLI; os worktrees originais continuam preservados. Não sobrescrever essas mudanças nem alegar migração/pacotes finais concluídos.

O usuário reiterou subagentes e já havia especificado Luna 6 médio: seis Luna foram de fato despachados, com posse isolada, sobrepondo a seleção de modelos dos arquivos locais. Todos liberaram suas janelas; o principal controla o build/teste serializado. Novo pedido de CPU: quatro núcleos físicos por tarefa; `cargo-fast.sh` agora fixa0-3, jobs4/test threads4. O governor já é performance, teto existente4.668.750kHz; nenhum clock foi alterado.

Paridade GPU da Demo **PASSOU**: seis cenas × cinco resoluções até1920x1080 × três tempos, tolerância2/255, referênciaCPU original. Corrigidos hash64, fract assinado, divisão com arredondamento exato e limites discretos que sofriam reassociaçãof32. Log `demo-parity-rounded-steps.log`. Isso prova a fonte procedural, não a exportação da timeline completa. Teste físico completo preparado em `demo-after.jsonl`, projeto `demo-heavy.fcproj` (642quadros,6blurs25,4transições,Lumetri/drop_shadow).

Correções adicionais verificadas: CLI35/35 e ClippyPASS (`cli-color-suite.log`); os9targetsUI antes vermelhos passaram55/55 e ClippyPASS. O oráculoCLI agora comparaRGB em vez deY com matrizes601/709 diferentes, sem alterar produto/tolerância/fixture. A interface mantém avisosGPU dentro do monitor, preservando status de comandos; testesCPU selecionam CPU individualmente sem fallbackpadrão. Export144/144 eplatform122/122 passaram integrados. Render teve1falha de teste novo (tempo fora do clipe); caso corrigido e rerunfocadoPASS. Gates completos ainda pendentes.

Revisão de lifetime achou erro pós-submit de transição sem índice retornado: backend agora conserva quarentena/OutputBufferGuard em erro de compositor. Correção integrada; `build-demo-final-cli.log` é o build atual/final do CLI antes do teste físico (sessão de execução97617 nesta conversa, consultar processo real). Nenhum subagente deve compilar em paralelo.

Novo insumo do usuário: `filmcraft-0.12.0.tar.gz` na raiz, SHA25683022ffecdc03adc113d8aaa54e5cab999047a92d0d531821a4681a4751d7dd2. Vendor puro já criado no worktree `filmcraft-0.12.0`, branch `upstream-0.12.0`, commit `a80860b6`, a partir de BASE limpo `upstream-0.11.0`9492203b. Excluídos14artefatos de target aninhado; diffexatamente7arquivos oficiais. Port/merge de customizações0.11 para0.12 AINDA pendente, assim como pacotesrelease ePRlocal.

Cota consultada:90% usados/10% restantes da janela300min. Pedido humano: atualizar checkpoint quando restarem5%. Heartbeat criado `checkpoint-filmcraft-aos-5-de-cota`, ativo a cada2min, gatilho usedPercent>=95; atualiza este arquivo e pausa a automação, sem interromper builds. Não tratar cota como motivo para afirmar conclusão. Nenhum novo .deb/.pkg final foi gerado.

Atualizado: 22/10/2026 ~01:00 (UTC-3). Leia ANTES de qualquer ação, nesta ordem: este arquivo → `memoria.md` (topo = estado vigente) → `PLAN.md` → `filmcraft-0.11.0/AGENTS.md` e `CLAUDE.md` → `~/.claude/CLAUDE.md` (regras globais).

## 1. Objetivo
FilmCraft (editor de vídeo Rust, upstream `storytold/filmcraft`) com export **estrito 100% GPU AMD** (VA-API H.264/HEVC + Vulkan DMA-BUF + compositor wgpu), fail-closed, sem leitura de pixels pela CPU, sem fallback CPU/FFmpeg. Portado para a **0.11.0**. Entregas: UM `.deb` Ubuntu amd64 + UM `.pkg.tar.zst` Arch **x86_64** (nunca aarch64); branch de PR **local** (sem push/PR); crédito só `@Silvazrlq`.

## 2. Regras operacionais (obrigatórias)
- pt-BR, respostas curtas; `rtk` antes de todo comando shell.
- Orquestrador + subagentes **somente Haiku** (até 6), cada um num worktree próprio; orquestrador só integra/decide/revisa.
- Cargo **sempre** via `diagnostico/cargo-fast.sh <args do cargo>` (ram_guard 95 %, -j12, testes 8 threads, `TEST_THREADS=1` p/ rerun de MemoryPressure, lld, sem debuginfo, `CARGO_INCREMENTAL=0`, target compartilhado `filmcraft-0.10.0/target`). Rodar de `/home/silvaz/FilmCraftV`.
- Disco < 8 GiB ⇒ liberar caches/artefatos obsoletos (o target inteiro é regenerável). `rm -rf` de pasta do workspace pode exigir aprovação do usuário.
- Esperar processos por PID; nunca `pgrep -f "<texto do próprio comando>"`.
- Commits verdes, inglês, sem push. Branch PR sem trailer de IA.

## 3. Mapa de pastas
- `filmcraft-0.11.0/` produto atual, branch `port-0.11.0` (HEAD `1fc569bb` + merges pendentes abaixo). Vendor puro: branch `upstream-0.11.0`.
- `upstream/` = repositório git (contém o `.git` comum de TODOS os worktrees). NUNCA apagar.
- `filmcraft-0.10.0/` obsoleto, mas guarda o target compartilhado, `target/acceptance-20261022` (fixtures .fcproj com caminhos absolutos) e `target/package-inputs/0.11.0-x86_64`.
- Worktrees de subagentes: `worktrees/wt-ui-cpu`, `worktrees/wt-platform-fix`, `worktrees/wt-export-tests`, `worktrees/wt-resident-fixes`, `worktrees/wt-cli-signal` (movidos para `worktrees/` em 23/10; branches `wt/*`, base `1fc569bb`). PR: `worktrees/filmcraft-pr` (branch `pr/amd-gpu-resident-export-0.11.0`, 9 commits, HEAD `361086d0`).
- `diagnostico/` logs/evidências/scripts; `diagnostico/phase6/` scripts da matriz física; `diagnostico/final-report/REPORT-0.11.0.md` (rascunho em inglês com TODO(evidence)) e `PR-DESCRIPTION.md`.
- `dist-test/0.11.0/{ubuntu-amd64,arch-x86_64}/` pacotes atuais (build debug, ANTES dos commits de clippy — refazer).
- `voice-worker/`, `worker-vulkan/` insumos de empacotamento.

## 4. Feito e verificado
- Port 0.10→0.11 (vendor + merge 3 vias, 0 conflitos); regressão: vídeo/áudio idênticos em 8 exports estritos.
- Export estrito H.264 + HEVC (hvcC vivo após 1º IDR corrigiu P-frames corrompidos), decode persistente, FX (76 na allowlist `RESIDENT_FX_PARITY`), transições (75/108 em `TRANSITION_AMD_PARITY`); não listados falham fechado.
- Testes: format/codecs/export 375/0, engine 662/0, platform 115/0, gpu 65/0, render 262/0, ui-egui 200/0 (antes do clippy). CLI: 1 falha conhecida (abaixo).
- fx_tests (5 falhas) corrigidos: harness usa `effects::apply`; block_dissolve com recíproco na GPU e na CPU (divisão f32 do WGSL não é correta-arredondada); VR `asin`→`atan2` + orçamento 1,5e-2 só p/ `vr_chromatic_aberrations`.
- i18n: strings novas traduzidas (es/pt-br/zh-cn/ja).
- Gates: `cargo fmt --check` PASS; `cargo clippy --workspace --all-targets -- -D warnings` PASS (commits `da442d70`,`71d7c86f`,`c5604e43`,`1fc569bb`).
- Graphify 0.11: `filmcraft-0.11.0/graphify-out` (31 786 nós).
- Pacote Arch: scripts revisados (`88bda7f9`): metadados não vazam, `.INSTALL`, `size` correto.
- Organização: `filmcraft-0.9.0` removido (conteúdo em `wip/amd-gpu-0.9.0-freeze`); excludes locais em `upstream/.git/info/exclude`.

## 5. Em andamento (podem ter terminado — confira `git -C <wt> log --oneline -5`)
| Worktree | Tarefa | Verificar |
|---|---|---|
| wt-ui-cpu | Opção "Export via CPU (manual)" no painel de export; desmarcada ⇒ GPU (`set_hardware_export(true)`); formatos ≠ H.264/H.265 forçam CPU (checkbox travado); campo `ExportUi.cpu_export`; testes + i18n | testes ui-egui, clippy |
| wt-platform-fix | `Display::open` não descartar EACCES; `Drop` de `EncodeSession` não destruir contexto/superfícies se sessão em quarentena (PLAN Fase 4 §3); teste sem assert do probe HEVC; testes HDR rejeitado e sem HDR probe no Linux | testes platform + export HEVC real 48 quadros |
| wt-export-tests | Testes: precedência NVENC>VA-API>software, matriz AMD/NVIDIA/híbrido/nenhum, 3 slots, `export.formats` = gate, contadores `export.hardware`; doc de `GpuRendering` | testes export+engine |
| wt-resident-fixes | 4K recusado por admissão de RAM (`crates/export/src/ram_guard.rs::admissible_slots`, capacidade host/2 sem heap); `step_resident` (job.rs ~760) sem `timed(Stage::…)` | 4K passa sem OOM; stages ≠ 0 |
| wt-cli-signal | SIGINT/SIGTERM no CLI → cancelamento cooperativo, sem `.filmcraft-export-*.tmp` órfão, saída 130/143 | 10 abortos sem temp |

### 5.1 PARADA por limite de uso (22/10 ~22:00 UTC-3) — estado real
Todos os 5 agentes foram interrompidos. NENHUM commitou: todo o trabalho está como alterações NÃO commitadas em cada worktree (`git -C wt-<x> status` / `diff`). Último estado relatado:
- wt-ui-cpu (11 arquivos): implementado; suíte ui-egui completa rodando; havia falhas em testes `color_ui` ainda não classificadas (podem ser regressão da mudança ou pré-existentes) → rodar `cargo-fast.sh test ... -p filmcraft-ui-egui` e comparar com `port-0.11.0`.
- wt-platform-fix (3 arquivos): testes e clippy OK; faltava só build do CLI + export HEVC estrito real (48 quadros) → rodar e commitar.
- wt-export-tests (5 arquivos): 5 testes PASSAM; o agente ia fazer MUTAÇÃO TEMPORÁRIA em produção (ordem de `register_encoder` em crates/export/src/lib.rs e limite de 3 slots) para ver os testes falharem e foi parado no meio → ANTES de commitar, conferir `git diff` e garantir que só há código de teste + doc de `GpuRendering`; reverter qualquer mutação em produção.
- wt-resident-fixes (3 arquivos): build do CLI com trace pronto; ia gerar fixtures 4K/1080p para medir a admissão de RAM; correção ainda NÃO validada → revisar diff, medir, testar.
- wt-cli-signal (4 arquivos): 2 testes novos passaram; faltava suíte completa do CLI + clippy + fmt.
- FilmCraft upstream lançou **v0.12.0 em 23/10/2026** (API GitHub: release + commit "Release 0.12.0"; CI agora roda `cargo xtask ci` em todo PR) → antes do PR será preciso migrar 0.11 → 0.12 (mesmo método vendor + merge 3 vias).

## 6. Próximos passos (ordem)
1. Para cada `wt/*` concluído e verde: `git -C filmcraft-0.11.0 merge --no-ff wt/<nome>`; resolver conflitos (provável em `crates/export/src/job.rs`).
2. Gates no HEAD: `cargo-fast.sh test --locked --offline --manifest-path filmcraft-0.11.0/Cargo.toml --workspace --no-fail-fast`; depois `cargo-fast.sh xtask layers|assets|wasm` (alias em `.cargo/config.toml`) e `xtask ci` (= fmt + clippy --release + test --release + layers + assets + wasm). Classificar falha nossa vs upstream (worktree em `upstream-0.11.0` p/ comparar).
3. `cargo-fast.sh build --release --locked --offline --manifest-path filmcraft-0.11.0/Cargo.toml -p filmcraft -p filmcraft-cli`.
4. Fase 6: `cd diagnostico/phase6 && CLI=<target>/release/filmcraft-cli bash fixtures.sh && bash matrix.sh && BENCH_N=3 bash bench.sh && bash negative.sh`. Preencher `REPORT-0.11.0.md`.
5. Pacotes a partir do release: strip → `package-inputs/0.11.0-x86_64`; `.deb` com `LC_ALL=C … packaging/linux/build-deb.sh` (comando completo em `memoria.md`, seção "0.11: testes e .deb"); Arch: `package-arch.sh <stage> <out> 0.11.0-1` (stage = usr/ do .deb + binários renomeados `*-bin`). Extrair e rodar export estrito de `acceptance-20261022/{tx,fx}.fcproj` (esperado bytes iguais aos anteriores: 905580 / 308706 no H.264).
6. Branch PR: refazer sobre a tag oficial v0.11.0 (commit `74242b51…`), commits que compilam um a um; remover string "Modified local build" (`crates/ui-egui/src/panels/dialogs.rs:463` + tsv) só no PR; atualizar `PR-DESCRIPTION.md`. Decisões pendentes do usuário: e-mail do autor (Silvaz.ip@icloud.com).
7. Organização final: `git worktree move` de `filmcraft-pr` e `wt-*` para `worktrees/`; mover target e fixtures (`acceptance-20261022` → `diagnostico/fixtures/`, reescrever caminhos absolutos nos `.fcproj`), `package-inputs` → `dist-test/0.11.0/inputs/`, atualizar `cargo-fast.sh`; `git worktree remove filmcraft-0.10.0`; `voice-worker` + `worker-vulkan` → `tools/` (atualizar comandos de empacotamento).

## 7. Bugs corrigidos (não reintroduzir)
- hvcC/avcC congelado na criação da sessão → P-frames HEVC corrompidos (usar `sample_entry()` vivo).
- Divisão f32 no WGSL em índices de bloco → usar multiplicação pelo recíproco.
- Harness de teste chamando `vfx::apply` (não cobre efeitos legados) → `effects::apply`.
- Strings `tl!` sem tradução quebram testes de i18n; `ru/uk` só aceitam rótulos de menu.
- `readelf` localizado quebra `build-deb.sh` → `LC_ALL=C`.
- `ram_guard.py` engole flags se faltar `--` antes do comando.
- ram_guard calcula o teto do cgroup a partir da RAM livre no início: com pouca RAM livre o rustc é estrangulado (build "infinito").
- Disco: 4 worktrees + debuginfo encheram 47 GiB → wrapper sem debuginfo.

## 8. Riscos / bugs possíveis
- `cargo test --workspace` nunca completou neste código: esperar falhas novas.
- Engine tests dão `MemoryPressure` com host > 90 % RAM (ambiental; rerun com `TEST_THREADS=1`).
- CLI `phone_vfr_clip_extract_gain_title_to_h264_mp4`: oráculo compara fonte sem tag (BT.601) com export BT.709 — export correto; não “consertar” o produto.
- VR chromatic: tolerância 1,5e-2 baseada em hipótese (precisão trig do driver) não provada.
- block_dissolve: oráculo CPU mudou (bordas de bloco podem diferir do upstream) — declarar no PR.
- 33 transições sem paridade + 4 sem rota GPU (cube_spin, flip_over, fold_motion, morph_cut): falham fechado.
- U/V 32–35 dB vs software (repack croma) sem explicação.
- CBR H.264 hardware −9,7 % do alvo numa amostra de 3 s (reavaliar em 60 s).
- `RUST_LOG` não tem efeito no CLI (logger só no app desktop).
- Commits da branch PR nunca compilados individualmente.
- Pacotes atuais são debug e anteriores ao clippy; nenhum teste de instalação real (dpkg -i / pacman -U).
- Na UI, com a nova opção, máquinas sem AMD+VA-API falham ao exportar até o usuário marcar CPU (intencional).
