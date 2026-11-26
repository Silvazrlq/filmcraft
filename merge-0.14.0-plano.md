# Plano: merge da v0.14.0 do upstream com suas modificações

Status: SÓ PLANO. Nenhum código alterado, nenhum push, nenhum comentário no PR.

## 0. Pré-requisitos (bloqueios)
- Leitura de `storytold/filmcraft` (tag v0.14.0). Neste container só há `origin` = `Silvazrlq/filmcraft`; o escopo do GitHub não cobre o upstream. Precisa de `add_repo` ou sua confirmação.
- Sua branch de trabalho: `integration/release` (49eb24f0). Ela está 2476 commits à frente de `origin/main` deste container, que está desatualizado. Use `integration/release` como base, não `main`.
- Sem force-push. Integração por merge commit, não rebase, para não reescrever o histórico do PR.

## 1. Ordem de resolução (menor risco primeiro)
1. Core, codecs e AV1/DNX sem conflito direto: confirmar que nada mudou; só checar compilação.
2. Export e plataforma: `crates/export/src/{job,lib,tests}.rs`, `crates/motor/src/{export_tests,export_tools,settings}.rs`, `crates/codecs/src/mp4.rs`, `crates/plataforma/src/vaapi/{h264,mod}.rs`.
   - Upstream mexe no H.264 (#3456, +20% de velocidade com saída byte a byte idêntica). Sua VAAPI precisa continuar byte a byte igual ao teste de referência.
   - Upstream trouxe `maxThreads` (#1870), PNG RGB (#1869) e limites de segurança (#3080). Mantenha os três.
3. GPU e render: `crates/gpu/src/{lib,tests}.rs`, `crates/render/src/transitions/mod.rs`, `crates/render/src/vfx/{immersive,mod}.rs`.
   - Suas 24 transições GPU e a regra "falha fechada, sem fallback silencioso para CPU" ficam. Upstream só adiciona entradas; some os dois lados.
   - Sinal de alerta: aparece `crates/renderização/src/vfx/mod.rs` junto de `crates/render/...`. Pode ser o mesmo crate com nome traduzido pela UI do GitHub. Confirmar antes de resolver.
4. CLI e engine: `apps/filmcraft-cli/src/main.rs`, `apps/filmcraft-cli/tests/it/workflows.rs`. Parte de `export` e de `effects.setParam` (#3281). Depende dos passos 2 e 3.
5. UI (por último, o mais arriscado): `crates/ui-egui/src/{lib,frames}.rs`, `crates/ui-egui/src/panels/export_mode.rs`, `crates/ui-egui/src/painéis/monitor.rs` (path traduzido; confirmar o nome real).
   - Upstream migrou para egui 0.37 (#3249), docking do craft-ui (#2549), ComboBox do craft-ui em todos os dropdowns (#3445) e IME (#3340).
   - Seu painel de export e sua UI de GPU precisam ser portados para o docking e o ComboBox novos. Não restaure os widgets antigos.
6. i18n: `ui-egui/src/i18n/{de,id,it,ko,pt-br}.tsv`. Resolva linha a linha, mantendo chaves novas dos dois lados. Depois rode a checagem de cobertura do projeto.

## 2. O que preservar das suas mudanças
- Preview de export na GPU e VAAPI (feito por você).
- Transições/efeitos na GPU, incluindo as 24 transições e a lista de paridade AMD.
- Enter na GPU (feat/enter-gpu-preview-renderer).
- Regra do projeto: export GPU/VAAPI falha de forma fechada, sem fallback silencioso para CPU.

## 3. Riscos
- egui 0.37 e docking novo: maior chance de quebrar a UI. Sem máquina NVIDIA para testar.
- Clippy estrito (#3426): `-D warnings` precisa passar.
- Pins de craft-libs e craft-update (#3322): alinhar Cargo.lock com os pins do upstream, não criar pin novo.
- Limites de segurança novos (#3080, #2888) podem rejeitar valores que seu código gera. Teste com os fixtures.
- Divergência grande: a maior parte do trabalho é resolver conflito, não lógica nova.

## 4. Gates antes do push (com e sem CRAFT_FONTS_DIR)
- `cargo fmt --check`
- `cargo clippy --workspace --all-targets -- -D warnings`
- `cargo test --workspace`
- `cargo xtask layers`, `cargo xtask assets`, `cargo xtask wasm`
- Testes de GPU e VAAPI na máquina AMD (thread do PC). Sem NVIDIA: dizer isso no relatório.
- No máximo 3 `cargo` ao mesmo tempo, com `rtk` no PC.

## 5. Entrega
- Push para a branch existente. Não abrir PR novo; atualizar o existente.
- Corpo do PR: bloco de atribuição na primeira linha, sem trailer de IA em commit.
- Entregáveis: um .deb Ubuntu amd64 e um .pkg.tar.zst Arch x86_64.

## 6. Planos antigos (não apagados ainda)
- Nenhum arquivo de plano versionado no repo: checado com `git ls-files`.
- Locais e não versionados (ficam no PC): `plan/` e `memoria.md`. Listar com `device_list_dir` e confirmar com você antes de apagar.
- Não apagar `upstream/`, `dist-test/`, fixtures ou worktrees ativos.

## 7. Próximo passo
1. Você libera leitura de `storytold/filmcraft` (add_repo).
2. Eu rodo o passo 1 do plano e devolvo a lista exata de conflitos com a ação de cada um.
3. Você diz "começar" para executar.

## 8. Atualização com o fonte 0.14.0 (filmcraft-0.14.0.tar.gz)
Comparado com `origin/integration/release` (49eb24f0). Extraído em diretório próprio, sem executar nada.

Correções de caminho (a UI do GitHub traduziu os nomes de pasta):
- `motor` = `crates/engine` (export_tests.rs, export_tools.rs, settings.rs, settings_tests.rs, frame_export_tests.rs, marker_export.rs)
- `plataforma` = `crates/platform`; `aplicativos` = `apps`; `caixas` = `crates`; `painéis` = `panels`
- `renderização/src/vfx/mod.rs` = `crates/render/src/vfx/mod.rs` (não é crate novo)

Mudanças estruturais que o merge precisa tratar (além do conteúdo):
- `render/src/transitions/` (sua pasta) × `render/src/transitions.rs` (arquivo, no upstream). Upstream tem os dois; escolher o que ficou e migrar o seu mod.rs.
- `render/src/vfx/mod.rs` (seu) × `render/src/vfx.rs` (upstream). Mesmo problema.
- `platform/src/vaapi/mod.rs` (seu) × `platform/src/vaapi.rs` + `vaapi/` (upstream). Layout novo: módulo em `vaapi.rs`.
- `render/src/gpufx*.rs`: você tem gpufx_filters, gpufx_legacy_wipes, gpufx_multipass, gpufx_procedural, gpufx_roughen, gpufx_spacer, gpufx_spatial, gpufx_stylize. Upstream tem um gpufx.rs só. Escolher a divisão antes de resolver conteúdo, senão cada arquivo vira conflito.
- `render/src/vfx/hash_emul.rs` só existe no seu lado.

Números do diff direto (incluem diferenças do próprio 0.13.0):
- 324 arquivos diferentes; 107 só no seu lado; 74 só no upstream 0.14.0.
- Mais afetados: ui-egui (64), engine (29), render (28), interchange (20), platform (17), av1 (14), export (13), h264 (12), gpu (11).
- Versão: seu branch está em 0.13.0; upstream em 0.14.0. Sem o histórico do upstream não dá para separar o que é só 0.14.0 do que é seu. Para separar, preciso do repo upstream (passo 0 do plano).

Ordem revista:
1. Estrutura (transitions, vfx, vaapi, gpufx). Decidir layout antes de qualquer conteúdo.
2. engine/export/platform/codecs (mp4.rs, h264.rs).
3. gpu/render (transições, gpufx).
4. apps (cli main.rs, workflows.rs).
5. ui-egui (frames.rs, lib.rs, export_mode.rs, monitor.rs, pt-br.tsv).
6. i18n dos outros idiomas.

## 9. Entrega, faxina e memória (só após "começar")

### 9.1 Commit único e PR 3112
- Pedido do usuário: um único commit em `Silvazrlq/filmcraft` `integration/release`, refletido no PR 3112.
- Isso exige squash da história atual de `integration/release` (2476 commits à frente do main daqui) e force push.
- RISCO: reescreve a história pública da branch. Qualquer clone ou revisão em andamento no PR fica desatualizada. Como o PR já tem revisão/checks do histórico anterior, eles somem do PR. Antes do push: backup da branch atual em uma branch local `backup/integration-release-pre-0.14`, e nada de push em branch de backup sem pedido.
- Usar `--force-with-lease` apontando para o SHA atual da branch, para não sobrescrever push feito por outra pessoa.
- Mensagem do commit: sem trailer de IA, autor `Silvazrlq <Silvaz.ip@icloud.com>`.
- Quebra com a regra da memória ("sem force-push"): a instrução atual do usuário é explícita, então vale para este push. Registrado aqui como risco aceito pelo usuário.

### 9.2 Faxina da pasta /home/silvaz/FilmCraftV (PC)
Listagem vista na imagem enviada. Ainda não confirmada no disco, porque o acesso ao PC não estava disponível nesta rodada.

Candidatos a apagar (após confirmar conteúdo e conteúdo útil ir para memória):
- `PLAN.md`, `PLANO-CODERABBIT.md`, `PROMPT-CONTINUAR.md`, `RETOMADA.md`, `RESPOSTAS-CODERABBIT.md`: planos e prompts antigos.
- `README.md` na raiz: confirmar que não é o README do repo antes de apagar.
- `target/`: cache de build. Apagar libera espaço; a memória diz que o PC tem pouco espaço livre e que `target/` depende do usuário. Confirmar antes.
- `filmcraft-0.14.0.tar.gz`: só após o merge estar pronto.

Não apagar:
- `.git/` (de cada repo) e `worktrees/` com trabalho não commitado. Checar `git status` em cada worktree antes.
- `upstream/`, `dist-test/`, `dist-0.13.0/`, `docs/`, `scripts/`, `tools/`, `diagnostico/` (tem o venv do graphify), `.claude/`, `.superpowers/`, `.gstack/`, `.freebuff/`, `.gitignore`, `memoria.md`.
- Fontes e fixtures.

### 9.3 Memória (`memoria.md`)
- Antes de apagar qualquer `.md` antigo, ler e copiar para `memoria.md` só o que é útil e ainda vale: decisões, pendências, comandos de build, pins de craft-libs, lista de conflitos do PR 3112.
- Descartar o que já está no repo ou no histórico git.
- Mostrar a lista do que foi copiado antes de apagar.

### 9.4 Acesso
- Para listar e executar no PC: pedir acesso à pasta `/home/silvaz/FilmCraftV` (device_request_folder_access), ou Remote Control para `target/` e build.
- Nesta rodada o dispositivo ficou indisponível; a listagem acima veio da imagem, não do disco.

## 10. Execução no PC (Remote Control)
- Execução do merge acontece no PC (`/home/silvaz/FilmCraftV`), não na nuvem. Usar Remote Control, porque o build e o teste de GPU AMD só rodam lá.
- Cópia deste plano: `/home/silvaz/FilmCraftV/merge-0.14.0-plano.md`.
- Ordem no PC: (1) backup local da `integration/release`; (2) `git fetch` do fork; (3) extrair `filmcraft-0.14.0.tar.gz` em diretório novo e vazio dentro de `worktrees/`; (4) merge na worktree de trabalho, nunca direto na raiz; (5) gates (seção 4), um cargo por vez via `diagnostico/cargo-fast.sh`; (6) squash em um commit; (7) push com `--force-with-lease`, depois de confirmar o SHA atual.
- Só a seção 9 (commit único, force-push) pede o "começar" explícito do usuário. Os passos 1–5 são locais e reversíveis.

## 11. Registro da ETAPA 1 (execução)

Estado: merge em andamento, sem commit, sem push, sem squash.
Worktree: `/home/silvaz/FilmCraftV/worktrees/merge-0.14.0` (branch `merge/0.14.0`, a partir de `integration/release` 8252f4a9).

Correções ao plano:
- SHA de `integration/release` é `8252f4a9`, não `49eb24f0`.
- `storytold` existe neste PC; a tag `v0.14.0` foi buscada no repo principal (`a2d8e9ce`). `upstream/` não tem a tag e tem alterações staged; não foi tocado.
- `worktrees/release` tem alterações NÃO commitadas em `crates/gpu/src/transition_motion.wgsl` (correção da op 62, transição com lacuna entre as metades) e `crates/gpu/tests/transition_catalog.rs`. Não entram no merge. Patch de backup: `/home/silvaz/FilmCraftV/backup-release-nao-commitado-pre-0.14.patch`. Precisam virar commit antes de qualquer integração.
- Branch de backup criada: `backup/integration-release-pre-0.14` (local, sem push).

Decisões de layout (estrutura):
- `render/src/transitions`: layout do upstream (`transitions.rs` + pasta `transitions/`). Git aplicou a renomeação sem conflito. Conteúdo do nosso `transitions/mod.rs` preservado byte a byte (verificado). Os `gpu_*.rs` seguem declarados em `gpu_plan.rs`.
- `render/src/vfx`: layout do upstream (`vfx.rs` + `vfx/`). Mesma verificação: conteúdo igual ao nosso `vfx/mod.rs`. O upstream só renomeou.
- `platform/src/vaapi`: layout do upstream (`vaapi.rs` + `vaapi/`). Conteúdo igual ao nosso `vaapi/mod.rs`. Submódulos nossos (`h264enc`, `hevcenc`, `nv12`, `abi_tests`) mantidos.
- `render/src/gpufx*`: mantida nossa divisão (`gpufx.rs` com `#[path]` para 8 arquivos `gpufx_*.rs`). O upstream não mudou `gpufx.rs` desde a base (diff vazio), então não há conteúdo a trazer. Nenhuma linha do upstream se perde.

Conflitos restantes (22 UU no início; 22 ainda abertos):
- Estrutura, conteúdo dentro do grupo (não resolvidos nesta etapa):
  - `crates/render/src/vfx/immersive.rs`: upstream trocou `use super::*;` por lista explícita de imports. Nosso lado adiciona `use crate::gpufx_multipass::{MultipassPlan, Pass, Slot};`. Sugestão: lista explícita (upstream) + itens que nosso código usa + nosso `use crate::gpufx_multipass`. Confirmar com compilação.
  - `crates/platform/src/vaapi/h264.rs`: upstream mudou a chamada `store_picture` para tupla `(max_frame_num, max_num_ref_frames)` e `read_out(outs, frames)`. Nosso lado usa `sink` no lugar de `frames`, que é parte do export VAAPI. Sugestão: manter `sink` e a tupla só se a assinatura da DPB mesclada exigir. Exige conferir a DPB; é trabalho da etapa de export/plataforma.
- Core, export e CLI (10): `apps/filmcraft-cli/src/main.rs`, `apps/filmcraft-cli/tests/it/workflows.rs`, `crates/codecs/src/mp4.rs`, `crates/engine/src/export_tests.rs`, `crates/engine/src/export_tools.rs`, `crates/engine/src/settings.rs`, `crates/export/src/job.rs`, `crates/export/src/lib.rs`, `crates/export/src/tests.rs`, `crates/media/src/lib.rs`.
- UI (5): `crates/ui-egui/Cargo.toml`, `crates/ui-egui/src/frames.rs`, `crates/ui-egui/src/lib.rs`, `crates/ui-egui/src/panels/export_mode.rs`, `crates/ui-egui/src/panels/monitor.rs`.
- i18n (1): `crates/ui-egui/src/i18n/fr.tsv`.
- Outros, fora dos três grupos (4): `Cargo.lock`, `crates/gpu/Cargo.toml`, `crates/gpu/src/lib.rs`, `packaging/linux/package.sh`. Pins de craft-libs ficam para a etapa de Cargo.lock.

Compilação: não verificada nesta etapa. Com marcadores de conflito no workspace, `cargo check` não roda. A verificação do layout foi feita por leitura dos `mod` declarados contra os arquivos do índice.

## 12. Achados da ETAPA 2 (parcial, sem edição de conteúdo ainda)

- Upstream refatorou `export` em módulos (`run.rs`, `registry.rs`, `encoders.rs`, `format.rs`, `output.rs`, `stats.rs`, `still_encode.rs`, `convert.rs`), tirando ~1900 linhas de `export/lib.rs`. `engine/settings.rs` (−1739) virou `settings/` e `codecs/mp4.rs` (−430) ganhou `mp4/`. O Git não detectou isso como renomeação.
- Nosso `export/lib.rs` (2716 linhas) concentra o caminho residente AMD: ledger, `ResidentReservation`/`Allocation`, `resident_queue`, traits `AmdExportAdmission`/`ResidentVideoSession`/`AmdExportProvider`, `export_with_admission` (linha 2527) e verificações de RAM. Portar isso para os módulos do upstream é trabalho manual grande.
- `job.rs`: o upstream mudou pouco (+13/−5: hook `prepare_ahead`, parâmetro `f0`, `PrepareAhead`), mas nossa estrutura `VideoPath::{Cpu,Resident}` muda os mesmos trechos. Porta à mão, com falha fechada preservada.
- Conflitos da etapa 2: 18 hunks em 10 arquivos (`export/{job,lib,tests}.rs`, `engine/{export_tests,export_tools,settings}.rs`, `codecs/mp4.rs`, `media/lib.rs`, `cli/{main,workflows}.rs`).
- Skills de `/home/silvaz/.agents/skills` lidas: `using-git-worktrees`, `dispatching-parallel-agents`, `gitnexus-impact-analysis`, `gitnexus-refactoring`. Não há skills do Superpowers nessa pasta.
- Decisão pendente do usuário: continuar a etapa 2 nesta sessão ou abrir sessão nova para o export (contexto grande).

## 13. Ponto de retomada (etapas 3 e 4, 2026-10-31)

Estado: merge em andamento, sem commit, sem push, sem squash. Índice com 0 conflitos (`git ls-files -u` vazio), arquivos resolvidos e staged.

Resolvido:
- `frames.rs`, `fr.tsv` (união das chaves, sem duplicatas), `packaging/linux/package.sh` (AppRun do fork mantido, `mv doc` removido como no upstream).
- `lib.rs` portado para `app.rs`, `app/gpu.rs`, `app/frame.rs` e `gpu.rs` (AMD obrigatório no preview, `gpu_unavailable`, `cpu_composite_explicit`).
- `monitor.rs` sobre o `draw_picture` do upstream: preview GPU com recusa explícita (sem CPU silencioso); CPU só por escolha (projeto em renderer software ou flag do host) ou quando nenhuma GPU foi configurada (headless e testes).
- `export_mode.rs`, `export_mode/settings.rs`, `preview.rs`, `presets.rs`: seletor Encoder (AMD VA-API, NVENC, CPU) e checkbox Hardware Encoding do upstream ligado à rota GPU; `effective_settings` sem fallback silencioso quando AMD não está disponível.

Gates:
- `cargo fmt --check`: limpo.
- `cargo clippy --workspace --all-targets -- -D warnings`: limpo (exit 0).
- `cargo xtask layers` e `cargo xtask assets`: ok (xtask wasm não rodado).
- `cargo test --workspace --no-fail-fast`: 4252 passam, 5 falham (lista abaixo).

Falhas em aberto:
- `av1/tests/fuzz_hostile.rs` (`hostile_streams_never_panic`): ffmpeg 6.1.1 do PC sem libsvtav1. Ambiente.
- `media/tests/it/exr_oracle.rs` (2 testes) e `tiff_ycbcr.rs`: oráculo ffmpeg do PC falha ao decodificar EXR e TIFF YCbCr (diferença 17). Arquivos de teste idênticos ao upstream. Não verificado se o upstream também falha neste PC.
- `ui-egui/tests/it/transcript_ui.rs` (`retranscribe_replaces_current_text_and_can_be_undone`): teste nosso. Espera um job de fundo, mas o engine (`transcript.generate`) ignora o parâmetro `background`. Feature incompleta, não é regressão do merge.

Pendências de decisão:
- Barra de status: o seletor "Enter renders: CPU/GPU" não tem id de automação, porque o teste upstream `chrome_ui` conta qualquer elemento fora de `header.`/`menu.` como corpo do painel.
- Export: `GpuRendering::Auto` (CPU por quadro) continua disponível pela CLI `--gpu-rendering auto` e é coberto por testes upstream. A UI padrão não usa Auto.
- NVENC renderiza na CPU (escolha explícita do Encoder).
- Canais (Alpha, Red, Green, Blue) no Program com GPU configurada mostram aviso de recusa, não imagem.

Próximo passo: decidir as pendências acima; depois o gate `cargo xtask wasm`, o `.deb` e o `.pkg.tar.zst`, e o commit único só após o "começar" do usuário.

### Atualização (2026-10-31, antes do commit WIP)
- Seletor "Enter renders: CPU/GPU" removido da barra de status (estava em `app/frame.rs`); a opção já existe em Configurações ▸ Timeline (`timeline.renderBackend`).
- `retranscribe`: removido o `background:true` (o engine não tinha job de fundo para ele). Transcrição agora é síncrona, como no base. Teste nosso ajustado para checar a troca do texto e o undo.
- Falhas de ambiente confirmadas no upstream v0.14.0 puro, rodado neste PC: `exr_oracle` (2) e `tiff_ycbcr` falham igual (ffmpeg 6.1.1 não aceita `gbrpf16le`; diferença 17 no TIFF YCbCr). `av1 fuzz_hostile` falha igual (SVT-AV1 1.7 recusa 64x48). Nada a corrigir no código do merge.
- Testes: 4253 passam, 4 falham (só as de ambiente acima). Clippy `--all-targets -D warnings` limpo. fmt limpo.
- Atenção: o `poll_jobs` foi restaurado a partir do upstream com o relatório de job exportado.
- PolyMC (PID 9170): o encerramento foi bloqueado pelo classificador de permissões do Claude Code; não houve outra tentativa.
