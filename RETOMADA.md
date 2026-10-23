# RETOMADA — FilmCraftV (para Claude ou Codex)

## >>> PONTO DE RETOMADA 2 (23/10/2026 ~16:00 BRT, cota 5 h quase no fim) — LEIA ESTE BLOCO PRIMEIRO <<<
Substitui o bloco "PONTO DE RETOMADA POR COTA" de 11:25 (a bateria B morreu; não existe mais processo rodando).

### Feito (commits na `port-0.12.0`, worktree `filmcraft-0.12.0`, autor Silvazrlq <Silvaz.ip@icloud.com>, SEM trailer de IA)
- `b836dc4d` GUI: preview de cenas demo na GPU (`materialize_frame_required_demo` + `GpuCompositor::composite_demo_display`; `GpuPlanKind` em `frames.rs`) e aviso de fim/erro de export na barra de status (`reported_jobs` em `lib.rs`). Testes novos: `demo_preview_is_generated_on_the_gpu_and_shown` (gpu), `a_finished_export_is_announced_in_the_status_bar` (ui-egui).
- `97620659` allowlist: +5 efeitos (gaussian_blur_legacy, directional_blur_legacy, reduce_interlace_flicker, wiggle, camera_shake sem motion blur) e +7 transições (burn_alpha, frame, grunge, radial_wipe, spin_motion, star_wipe, vr_iris_wipe). Tolerância do teste f32 de transições = 1e-3 (f16 = 2e-3 inalterado).
- `fdd2db02` rotate_3d + basic_3d (`SpatialOp::Projective3d`, opcode 75; perspective 0 falha fechado) e lens_flare (`ProceduralOp::LensFlare`, opcode 109). ARMADILHA: `fx.wgsl` roteia por faixa de opcode (64..=75 spatial, 96..=106 e 109 procedural); opcode fora da faixa PASSA A IMAGEM DIRETO (caso identidade passa sem rodar nada).
- Total na allowlist: efeitos 76→84 (+3 intrínsecos motion/opacity/time_remap), transições 75→82 de 108. Falham fechado: 44→41 efeitos reais; 26 transições + 4 sem rota.
- Pacotes: `dist/0.12.0/ubuntu-amd64/x86_64/*.deb` e `dist/0.12.0/arch-x86_64/*.pkg.tar.zst` (scripts `scripts/01..03`; 03 foi corrigido: a pasta de saída Arch NÃO pode existir). Regerar após qualquer mudança: `CARGO_TARGET_DIR=/home/silvaz/FilmCraftV/filmcraft-0.10.0/target JOBS=11 bash scripts/01-compilar.sh && bash scripts/02-gerar-deb.sh && bash scripts/03-gerar-arch.sh`.
- Verificado: decodificador VA-API usado na timeline (598 frames HW, 0 SW, 0 fallback; só H.264 medido). No preview o frame volta à CPU (vaGetImage); só o export estrito é zero-copy.
- Matriz de efeitos estrita (`diagnostico/phase6/effects_matrix.py`, `out/effects_matrix*.tsv`): rodada 1 = 84/130 OK.
- Limpeza: worktrees obsoletas removidas (diffs em `diagnostico/archive-obsoletos/`); ~5 GB liberados. Ainda existe `filmcraft-0.10.0` (hospeda o target compartilhado, 35 GB).

### FALTA (ordem sugerida)
1. Fase 6 LIMPA no binário final (`dist/inputs/0.12.0-x86_64/filmcraft-cli`; fixtures já refeitos em `diagnostico/phase6/fixtures`): `matrix.sh`, `BENCH_N=3 bench.sh`, `negative.sh` (+4K, 1080p60, 10 min). Não rodar nada pesado em paralelo. Resultados parciais contaminados: 1080p30 HW ≈13,4 fps limpo.
2. Gates na 0.12: `cargo xtask ci` (nunca rodou), `test --workspace` debug, `clippy --workspace --all-targets -D warnings`, `xtask layers/assets/wasm`, e por último `test --release --workspace` (~2 h). Só rodei render+gpu+ui-egui export_ui+clippy desses crates.
3. PR local `pr/amd-gpu-resident-export-0.12.0` (worktree `worktrees/filmcraft-pr-012`): cherry-pick de b836dc4d, 97620659, fdd2db02 e do i18n (5 tsv de f78510de) e `cargo check --locked --all-targets` por commit. PR #1256 do upstream NÃO está no v0.12.0 (achado de um Haiku, não confirmado na rede): risco ALTO de conflito em va.rs/ffi.rs/mod.rs/h264enc.rs/settings.rs; integrar os 6 commits do lloyd (`origin/pr1256`) preservando autor, antes de qualquer submissão.
4. Fechar `diagnostico/final-report/REPORT-0.12.0.md` (9 `TODO(evidence)`; números novos: 84 efeitos/82 transições) e `PR-DESCRIPTION-0.12.md`.
5. Próximos efeitos (viabilidade já levantada por Haiku): FÁCEIS vr_digital_glitch, posterize_time (remapear source_time), clone, spacer (variante combinada), vr_blur→vr_sharpen→vr_denoise, focus_blur, roughen_edges. Exigem mudar o contrato do plano: texto (atlas), echo, track_matte/compound_blur (2ª textura). Não portar: paint_bucket, write_on. Transições: 8 do grupo ruído já entraram; faltam grupos D/E (whip, shape_dissolve, zoom_blur, slice, page_peel e 11 com kernel diferente).
6. Mover o target compartilhado para `/home/silvaz/FilmCraftV/target` e remover `filmcraft-0.10.0`; regenerar Graphify (0.12); atualizar `memoria.md`; commit final do repo raiz (autor Silvaz.ip@icloud.com).

### Regras vivas (não quebrar)
pt-BR, curto; prefixo `rtk`; skills using-superpowers/systematic-debugging/verification-before-completion; só Haiku como subagente (≤6; Haiku não pode rodar cargo em paralelo: um cargo por vez); Graphify antes de ler arquivos; nada de push/PR/merge; crédito só @Silvazrlq; sem FFmpeg/CPU fallback no produto (FFmpeg só como oráculo de teste); NUNCA `pkill -f` com texto do próprio comando (mata o shell). Parar e gravar retomada com ~3 % de cota.

### Limitações a declarar
44→41 efeitos e 26+4 transições sem GPU (falham fechado); 2 mensagens de erro da UI ainda em inglês (frames.rs, lib.rs); nada testado em instalação real do .deb/Arch; só AMD RENOIR; HEVC Main10/NVENC não testáveis aqui; CBR −9,7 % numa amostra de 3 s; chroma U/V 32–35 dB sem explicação.

---
(o bloco abaixo é o ponto de retomada anterior, histórico)

## >>> PONTO DE RETOMADA POR COTA (23/10/2026 ~11:25 BRT, 95% da janela de 5 h; renova ~14:20 BRT) <<<
Para o próximo agente (Claude ou Codex). Tudo abaixo é fato verificado; o resto do arquivo é histórico.

### 1. Onde estamos
Código 0.12.0 PRONTO e commitado: worktree `filmcraft-0.12.0`, branch `port-0.12.0`, HEAD `f78510de` (sobre `e60c57a2` merge e `f99ebce4`). Autor `Silvazrlq <Silvaz.ip@icloud.com>`. Working tree limpo. Sem push.
Gates verdes NA 0.12 (logs em `diagnostico/retomada-20261023/`): fmt (`gA-fmt.log`), clippy debug (`gA-clippy.log`) e release (`gA-clippy-rel.log`), `test --workspace` debug = 3846 ok / 5 falhas AMBIENTAIS (ffmpeg 6.1.1; idênticas no vendor puro: av1 fuzz_hostile, matroska mjpeg_ac3, media exr_oracle x2, tiff_ycbcr) / 50 ignorados (`gA-test.log`), xtask layers+assets(69)+wasm(49) (`gB-xtask-*.log`), ui-egui lib 200/200 (`gB-ui-lib.log`), per_id_parity_report 75 PASS/33 FAIL = allowlist exata (`gB-parity-report.log`). Binários release 0.12.0 prontos em `filmcraft-0.10.0/target/release/{filmcraft,filmcraft-cli}`.

### 2. O que está RODANDO sozinho (não gasta cota): `diagnostico/retomada-20261023/gatesB.sh` (PID no `gatesB.pid`)
Fases em `gatesB.status`; logs `gB-p6-fixtures|matrix|bench|negative.log` e `gB-test-release.log` (cada um termina com `exit=N`); final = arquivo `gatesB.done`. Ordem: Fase 6 (fixtures -> matriz -> bench N=3 -> negativos; CLI=release) e por ÚLTIMO `test --release --workspace` (~2 h, 228 alvos; falhas esperadas = as 5 ambientais). Sem monitor ativo: se `ps` mostrar o script vivo, apenas aguarde. Para PARAR tudo: `pkill -f gatesB.sh; systemctl --user stop 'filmcraft-ram-guard-*.scope'`. Se o cgroup estrangular (rustc a ~20%): `systemctl --user set-property --runtime filmcraft-ram-guard-<pid>.scope MemoryHigh=7500M MemoryMax=8000M`.

### 3. O que FALTA (ordem)
1. Ler os resultados de `gB-*.log`; classificar falhas (nossa vs ambiental) com `systematic-debugging`; corrigir se for nossa.
2. PR: branch `pr/amd-gpu-resident-export-0.12.0` (13 commits sobre v0.12.0, worktree `worktrees/filmcraft-pr-012`). Ressincronizar com `f78510de` (5 .tsv de/fr/id/it/ko + remoção do bloco `[package.metadata.deb]` de `apps/filmcraft/Cargo.toml`, que a PR já omite) e rodar `cargo check --locked --all-targets` COMMIT A COMMIT (roteiro em `diagnostico/final-report/PR-0.12-BUILD-CHECKLIST.md`; risco: commits 5-6, testes de gpu usam filmcraft_export). Sem trailer de IA, autor Silvazrlq.
3. Rodar UMA vez `scripts/01-compilar.sh`, `02-gerar-deb.sh`, `03-gerar-arch.sh` (já escritos; só `bash -n` testado). Saída `dist/0.12.0/`. O usuário rodará depois os mesmos 3 scripts manualmente. Conferir conteúdo (`dpkg-deb -c`, `bsdtar -tf`); NÃO há teste de instalação real.
4. Preencher TODO(evidence) de `diagnostico/final-report/REPORT-0.12.0.md` com os números da Fase 6; revisar `PR-DESCRIPTION-0.12.md`; renomear/entrar o ADR como `docs/adr/0003-...` na PR se o usuário quiser.
5. Organização: mover target `filmcraft-0.10.0/target` -> `/home/silvaz/FilmCraftV/target` (atualizar `diagnostico/cargo-fast.sh` e `scripts/_comum.sh` já usa `$ROOT/target`), remover worktrees/pastas obsoletas `filmcraft-0.10.0`, `filmcraft-0.11.0` (`git -C upstream worktree remove`), pedir autorização para `rm -rf` se bloquear.
6. Graphify da 0.12 (código mudou): `diagnostico/graphify-build.py` + venv `diagnostico/graphify-venv` com ram_guard; ver `filmcraft-0.11.0/graphify-out/GRAPH_USAGE.md`.
7. Commit final do repo raiz (autor Silvaz.ip@icloud.com), `memoria.md` e este arquivo atualizados; avisar o usuário.

### 4. Regras vivas do usuário
pt-BR curto; `rtk` antes de shell; só subagentes Haiku (até 6, em paralelo, para o que não usa cargo); orquestrador integra; Graphify ANTES de ler arquivo bruto; skills using-superpowers/systematic-debugging/verification-before-completion; um cargo por vez (ram_guard 95%); use ~90% CPU só com um cargo; não declarar sucesso sem evidência; sem push/PR; crédito só @Silvazrlq; entregar UM .deb amd64 e UM .pkg.tar.zst x86_64; tudo que o PLAN.md pede deve ser feito e testado. Quando a cota chegar a ~97%: parar e atualizar este bloco.

### 5. Riscos/limitações a declarar
whip + 32 transições sem paridade AMD (+4 sem rota GPU) e 7 efeitos fora da allowlist falham FECHADO por projeto; `whip` causa não provada; sem teste de instalação real; 2 mensagens técnicas de erro da UI continuam em inglês (frames.rs:857, lib.rs:446: tl! não funciona em worker thread e lib.rs:446 vai para log); CBR -9,7% numa amostra de 3 s; chroma U/V 32-35 dB vs software sem explicação; tolerância VR chromatic 1,5e-2 sem prova; só AMD RENOIR testado.

---

## ESTADO ATUAL — 23/10/2026 ~11:30 (Claude) — LEIA ESTE BLOCO PRIMEIRO

**Produto atual = 0.12.0**: worktree `filmcraft-0.12.0`, branch `port-0.12.0` (merge `e60c57a2` de `port-0.11.0` sobre o vendor oficial `upstream-0.12.0`; zero conflitos). `filmcraft-0.11.0` é obsoleto (remover depois). Tags oficiais v0.11.0 (74242b51) e v0.12.0 (274c4cf8) já buscados em `upstream/`.
Autor dos commits: `Silvazrlq <Silvaz.ip@icloud.com>` (decidido pelo usuário). Repo raiz commitado (5e7647c). Sem push em lugar nenhum.

Feito e verificado nesta fase: 3 falhas nossas da suíte corrigidas (golden Emboss, gpu export_pipeline, gpu transition_catalog/whip) e verdes; fmt/clippy(debug+release)/xtask layers+assets+wasm verdes na 0.11; fmt+clippy debug verdes na 0.12; commit `f99ebce4` (WIP integrado). Falhas restantes da suíte debug são ambientais (ffmpeg 6.1.1 local; falham igual no vendor puro): av1 fuzz_hostile, matroska mjpeg_ac3, media exr x2, tiff_ycbcr.
Em andamento: `diagnostico/retomada-20261023/gatesA.sh` (status em `gatesA.status`, logs `gA-*.log`): test debug workspace -> (xtask: BUG de caminho relativo, refazer a mão dentro de filmcraft-0.12.0 com log absoluto) -> clippy --release -> build release. Depois: `test --release --workspace` COMPLETO (228 alvos, ~2h; o usuário exigiu testar tudo), Fase 6 (`diagnostico/phase6`), per_id_parity_report, rodar os 3 scripts.
**Entrega ao usuário**: `scripts/01-compilar.sh`, `02-gerar-deb.sh`, `03-gerar-arch.sh` (já escritos, só `bash -n` testado; rodar uma vez antes de entregar; saída em `dist/<versão>/`). libstdc++6 amd64 .deb é baixado por `apt-get download` se faltar.
PR: branch `pr/amd-gpu-resident-export-0.12.0` (13 commits sobre v0.12.0, worktree `worktrees/filmcraft-pr-012`, checklist em `diagnostico/final-report/PR-0.12-BUILD-CHECKLIST.md`). PENDENTE: `cargo check --locked` commit a commit; ressincronizar com as correções posteriores do port (i18n de/fr/id/it/ko + tl! em frames.rs/lib.rs; bloco `[package.metadata.deb]` já removido do port e da PR).
Auditoria de regras: `diagnostico/final-report/RULES-AUDIT-0.12.md` (sem GPL, unsafe só em platform; achados de i18n/maintainer em correção).
Relatórios: `REPORT-0.12.0.md`, `PR-DESCRIPTION-0.12.md`, `ADR-0003-three-slot-resident-ledger.md` (em `diagnostico/final-report/`). Preencher TODO(evidence) após Fase 6.

### Armadilhas desta fase (não repetir)
- `cargo-fast.sh` agora usa 11 CPUs; ram_guard calcula o teto do cgroup pela RAM livre no INÍCIO: com release o cgroup estrangula (rustc a 20%). Corrigir na hora com `systemctl --user set-property --runtime filmcraft-ram-guard-<pid>.scope MemoryHigh=7500M MemoryMax=8000M`. Use JOBS=6..8.
- `test --release --workspace` compila 228 binários de integração (82 só de UI): ~2 h. Rode por último.
- `xtask` precisa rodar de dentro do workspace (`cd filmcraft-0.12.0`), e `xtask wasm` chama `rustup`: uma atualização de toolchain no meio quebrou o `stable` (reinstalado, agora 1.99.1). Evite rodar rustup durante builds.
- Dentro de scripts, após `cd`, use caminhos ABSOLUTOS de log (o `gatesA.sh` perdeu logs por caminho relativo).
- Agentes Haiku não conseguem gravar relatórios `.md` (o harness bloqueia): o orquestrador grava.

---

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
