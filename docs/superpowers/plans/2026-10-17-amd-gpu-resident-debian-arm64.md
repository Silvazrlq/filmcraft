# FilmCraft: pipeline AMD residente na GPU e pacotes Debian

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver AMD GPU-resident timeline/export for the full registered effect and transition catalogs, plus Debian packages for amd64 and aarch64.

**Architecture:** Negotiate Vulkan Video only when the complete codec path is supported; otherwise use VA-API on the same AMD DRM device. Keep frame pixels in GPU memory, allow GPU-to-GPU copies, and bound asynchronous export with owned slots and backpressure.

**Tech Stack:** FilmCraft 0.9.0 Rust workspace, wgpu/Vulkan, ash, Linux DRM PRIME/DMA-BUF, VA-API, WGSL, Debian packaging.

**Spec:** [ADR 0002](../../../filmcraft-0.9.0/docs/adr/0002-amd-video-backend.md), confirmed user decisions below, and the per-subagent plans linked from [`subagents/README.md`](../../../filmcraft-0.9.0/docs/superpowers/plans/subagents/README.md).

## Global Constraints

- Select AMD integrated or discrete devices (`vendor_id = 0x1002`); reject software adapters and `llvmpipe`.
- Prefer complete Vulkan Video support; otherwise require same-node VA-API. Fail closed when no full GPU route exists.
- Never move decoded or composited video pixels through CPU memory in AMD-required mode; GPU-to-GPU copies are allowed.
- Keep at most three owned frames in flight; reduce depth under memory pressure; preserve the 90% system-RAM ceiling.
- Implement every registered video effect and transition ID without silent omission or CPU fallback.
- Maximize useful GPU work; do not promise fixed 100% occupancy or disable thermal/power protections.

## Review Focus

- Vulkan/VA-API candidates on different DRM nodes must fail before frame work.
- Partial Vulkan Video queue/profile/format support must choose eligible same-node VA-API or fail with route reasons.
- DMA-BUF modifiers, plane layouts, ownership, and synchronization must reject unsupported interop without CPU readback.
- Cancellation, worker failure, or memory pressure must release each slot once and preserve project/UI state.
- Every catalog ID must retain parameter, timing, alpha, and visual semantics across GPU execution.

---

**Objetivo:** manter os frames de vídeo na GPU entre decode, efeitos, composição, apresentação e encode, sem fallback silencioso para processamento de pixels na CPU; entregar `.deb` amd64 e arm64.

**Estado:** execução autorizada. Migração do código local 0.8 para a base oficial 0.9 concluída como checkpoint; Tasks 2–7 continuam abertas. O caminho residente permanece indisponível até integração e validação.

**Arquitetura:** estender os contratos existentes para recursos GPU com propriedade e sincronização explícitas. Vulkan/wgpu renderiza; VA-API aciona o mecanismo de vídeo AMD. O mesmo frame residente alimenta timeline e exportação.

**Base atual:** release oficial FilmCraft 0.9.0, commit `4a69a038d32761f604b3c7e4845b21fb40b3cbe4`. Fonte de integração: `filmcraft-0.9.0/`, branch `codex/local09-amd-resident`. Fonte local anterior 0.8.0: commit `f03e21556d8e3a7155b91892d958debd5255d7af`, preservada em `filmcraft-0.8.0/`.

## Decisões confirmadas pelo usuário — 2026-10-18

- Selecionar AMD integrada ou dedicada (`vendor_id = 0x1002`); recusar adaptadores CPU/software. No Ryzen 5 5600GT desta máquina, RADV enumera `AMD Radeon Graphics (RADV RENOIR)`, dispositivo integrado `0x1002:0x1638`. A APU usa memória unificada: `DEVICE_LOCAL` não significa VRAM dedicada.
- Negociar Vulkan Video H.264/H.265 quando extensões, fila de encode, perfil e formatos forem compatíveis. Se Vulkan Video não estiver disponível, selecionar VA-API AMD no Linux. Ambos os modos devem manter pixels na GPU; se nenhuma rota GPU completa servir, falhar com erro explicativo, nunca voltar a processar pixels na CPU. O RADV/Mesa 25.2.8 deste host não anuncia `VK_KHR_video_*`.
- Permitir cópia GPU→GPU quando armazenamento `STORAGE` não puder ser combinado com a entrada de vídeo ou quando formato/modificador exigir staging GPU. Proibir map/readback/upload de pixels pela CPU no modo AMD obrigatório.
- Manter o `RendererPool` limitado do 0.9 e adicionar consumidor VA-API dedicado com canal limitado a três slots. Tentar até três quadros em voo; reduzir a profundidade sob pressão e aplicar backpressure, contando buffers, superfícies VA-API, working textures e bitstreams no orçamento. Proteger a RAM geral com teto de 90%; usar o orçamento do heap de vídeo até o limite reportado pelo driver, sem ultrapassar o limite combinado na APU.
- Cada slot possui recursos e buffers codificados próprios. `vaEndPicture` pode submeter o trabalho; aposentar o frame mais antigo e chamar sincronização VA-API apenas quando seu bitstream precisar ser lido. Não reutilizar slot até completar submissão GPU, encode e cópia do bitstream; preservar timestamps e ordem.
- Maximizar trabalho útil e registrar profundidade da fila, ocupação e FPS. `100%` de utilização é aspiração, não critério fixo; não injetar trabalho artificial nem reduzir qualidade. Não desativar limites térmicos ou de potência do driver; consultar somente os parâmetros de throughput/qualidade que o backend reporta.
- Cobertura-alvo de efeitos/transições: todos os IDs registrados, inclusive os não usados pelo projeto atual e os legados (`diagnostico/goal-20261018-release09/gpu-catalog-coverage.json`). Conteúdo sem rota GPU explícita falha no modo obrigatório.

## ADR de backend

A decisão permanente sobre Vulkan Video preferencial, VA-API AMD para drivers sem Vulkan Video, memória UMA e fila de três slots está em [`filmcraft-0.9.0/docs/adr/0002-amd-video-backend.md`](../../../filmcraft-0.9.0/docs/adr/0002-amd-video-backend.md).

## Planos por subagente

O índice define responsáveis, escopos e ordem de dependência: [`subagents/README.md`](../../../filmcraft-0.9.0/docs/superpowers/plans/subagents/README.md). Cada pasta de subagente contém `PLAN.md` e `README.md` com o vínculo do responsável.

## Checkpoint de migração para 0.9 — 2026-10-18

- Port local do 0.8 aplicado sobre a fonte oficial 0.9 em `filmcraft-0.9.0/`; detalhes e inventário estão em `PORT-REPORT.md` na raiz do worktree de integração 0.9. Os arquivos adicionais locais, incluindo Whisper `voice.rs`/`vulkan.rs`, H.264/HEVC VA-API, testes e manifesto de recuperação foram preservados. A fonte 0.8 continua intacta.
- Manter a correção upstream do renderer pool `8309f21a6c3f34ddf190af7fd9bfd913053a1fd5`, `RendererPool.capacity`, `Pipeline::render_batch_limit` e `crates/export/tests/renderer_reentrancy.rs`. O port mantém esse limite e aplica limites de frames/memória locais em cima dele.
- `cargo metadata --locked --no-deps --format-version 1`, `cargo fmt --all --check`, `git diff --check` e `bash -n packaging/linux/build-deb.sh` passaram. Executar `packaging/linux/build-deb.sh` sem entradas terminou com código 2 e mensagem de entradas ausentes esperada; o shebang foi corrigido para Bash por compatibilidade com `BASH_SOURCE` em `packaging/env.sh`.
- Não foi executado build, teste, benchmark, pacote, instalação nem validação em GPU. Tasks 2–7 seguem abertas. `AmdRequired` continua retornando `Unsupported`: a conversão NV12 e a importação DMA-BUF não estão ligadas ao encoder/pipeline. Não alegar GPU residente, zero-copy, execução em tempo real ou sucesso físico ARM64.
- Task 1 agora consiste em usar esta fonte 0.9 já migrada como base canônica. Antes de avançar para builds, aguardar liberação do worker ARM e seguir o guard de RAM; preservar `upstream/` staged.

## Limites físicos e escopo

- CPU zero em absolutamente tudo é inviável: sistema operacional, interface, submissão de comandos, áudio, leitura do arquivo comprimido e gravação dos pacotes continuam exigindo CPU. O objetivo executável é eliminar processamento pesado e trânsito de **frames de vídeo descomprimidos** pela CPU.
- Utilização fixa de 100% não é um requisito tecnicamente garantível. Manter o mecanismo de vídeo abastecido, respeitando referências, sincronização e memória; não criar trabalho artificial para elevar percentuais.
- Um projeto arbitrário pode exceder a capacidade da GPU. Priorizar a timeline e limitar as filas para conservar a resposta da interface.
- Esta fase cria planos e não executa testes. Os subplanos definem verificações automatizadas e em hardware para a implementação; builds e pacotes isolados não comprovam desempenho, tempo real, qualidade visual ou zero-copy em execução.
- Preservar autoria, licenças, projetos, Whisper e alterações existentes. FFI/`unsafe` continuam restritos a `crates/platform`; respeitar as camadas existentes.

## Integridade da base e port

`upstream/` continua sendo worktree separado em `cee1feb`, com alterações VA-API H.264 staged. Não é a fonte de integração. Usar `filmcraft-0.9.0/` na release oficial `4a69a038d32761f604b3c7e4845b21fb40b3cbe4`, contendo o port local de 0.8. Preservar ambos worktrees.

O port preserva encoder H.264 VA-API, HEVC Main VA-API 8-bit SDR, probe assíncrono, limites de frames, cancelamento/saída e integração Whisper. HEVC Main10/HDR e GPU-resident ponta a ponta continuam ausentes. Artefatos de modelo/worker não foram empacotados. Consulte `RESTORE-MANIFEST.md` e `PORT-REPORT.md` na fonte 0.9 para proveniência e limites.

## 1. Fixar a fonte canônica 0.9 sem perder o port local

**Arquivos:** `diagnostico/filmcraft-v0.8.0-source.tar`, `diagnostico/migration-0.8.0/source.patch`, handoff de 16/10, `voice-worker/` e alterações posteriores registradas nos artefatos Local3.

- [x] Recuperar a fonte oficial 0.9.0 e portar nela as alterações locais necessárias de 0.8.
- [x] Manter a integração staged em `upstream/` preservada; criar branch/worktree isolada para a fonte 0.9.
- [x] Reutilizar encoders H.264/HEVC locais e seus limites de memória, mantendo correção e teste do renderer pool oficial. Não portar HEVC novamente das PRs #1774/#1612/#408.

**Entrega:** fonte canônica identificável em `filmcraft-0.9.0/`, com port H.264/HEVC/Whisper e integridade do renderer pool preservados. Validação declarativa e de formatação passou; build e runtime continuam pendentes.

## 2. Introduzir o caminho AMD obrigatório

**Arquivos na fonte canônica:** `crates/export/src/settings.rs`, `lib.rs`, `pipeline.rs`, `job.rs`; `crates/platform/src/lib.rs`; inicialização GUI/CLI e painel de exportação existente.

- [ ] Acrescentar a seleção obrigatória de renderização GPU e encode VA-API, reutilizando os seletores existentes.
- [ ] Selecionar GPU física AMD (`0x1002`, integrada ou discreta) e casar seu DRM render node com Vulkan/VA-API; rejeitar adaptador software/llvmpipe, dispositivos incompatíveis e negociação incompleta.
- [ ] Tentar Vulkan Video só após confirmar `VK_KHR_video_queue`, `VK_KHR_video_encode_queue`, extensão de codec, fila/profile H.264 ou H.265 e formato da imagem. No Linux AMD, usar VA-API se Vulkan Video não estiver anunciado; manter o modo fail-closed para pixels CPU.
- [ ] Aplicar ao runtime do app o teto geral de RAM de 90% aprovado pelo usuário. O guard de builds continua separado em 83% de parada / 85% de emergência.
- [ ] Propagar motivo de indisponibilidade até GUI/CLI/MCP. Não substituir por software, NVENC, outro codec ou efeito simplificado nesse caminho.

**Entrega:** o modo AMD solicitado executa no hardware compatível ou encerra a operação com erro tratável.

## 3. Manter decode, composição e encode no mesmo domínio GPU

**Arquivos:** `crates/frame/src/lib.rs`; `crates/platform/src/vaapi/{ffi.rs,va.rs,mod.rs,h264enc.rs,hevcenc.rs}`; `crates/gpu/src/{lib.rs,export_renderer.rs}`; contratos de exportação e fontes de mídia.

- [ ] Estender `VideoFrame`, `FrameRenderer` e `VideoEncoder` para referências opacas a recursos residentes, mantendo o contrato CPU existente para outros modos.
- [ ] Implementar a parte Linux que falta: compartilhar superfícies VA-API e recursos wgpu por DRM PRIME/DMA-BUF, negociando formato, planos, strides, offsets, modificadores e sincronização no mesmo dispositivo.
- [ ] Consultar `VK_EXT_memory_budget` quando disponível; contabilizar memoria UMA compartilhada, render targets, superfícies codec e bitstreams no teto geral de 90%. Nunca confundir heap compartilhado `DEVICE_LOCAL` com VRAM dedicada.
- [ ] Definir propriedade de descritores, superfícies e fences; manter recursos vivos até o consumidor terminar. Confinar a ponte nativa e o acesso HAL necessário à fachada autorizada de `crates/platform`.
- [ ] Encaminhar superfícies decodificadas ao compositor e saída NV12 à superfície de entrada do encoder. Remover do modo obrigatório `map_async` de pixels, `Vec<f32>`/RGBA intermediários, conversão CPU e upload NV12 pela CPU.
- [ ] Admitir cópias GPU→GPU quando o driver exigir. Se não houver interoperabilidade possível, retornar indisponibilidade; reportar explicitamente se o caminho usa import compartilhado ou cópia GPU.

**Referência:** [issue #1379](https://github.com/storytold/filmcraft/issues/1379). Ela descreve a arquitetura; não fornece uma implementação Linux pronta. A [PR #1021](https://github.com/storytold/filmcraft/pull/1021) serve apenas de referência para propriedade/sincronização, pois implementa Windows.

**Entrega:** caminho de recursos GPU compartilhados; esta é a parte nova indispensável do trabalho.

## 4. Reaproveitar conversão de cor e efeitos GPU existentes

**Arquivos:** `crates/gpu/src/{fx.rs,fx.wgsl,lib.rs}`, novos módulos de conversão derivados da #1284; `crates/render/src/{gpufx.rs,plan.rs,colorman.rs}` e consumidores de títulos, legendas e transições.

- [ ] Portar a matemática e o shader YUV da [PR #1284](https://github.com/storytold/filmcraft/pull/1284), produzindo a entrada GPU do encoder. Não importar seu readback de planos para CPU.
- [ ] Produzir NV12 para H.264/HEVC Main. Acrescentar P010 e HEVC Main10/HDR somente com entrada, sinalização e encoder completos; o shader 8-bit da #1284 não fornece esse suporte.
- [ ] Extrair da [PR #2133](https://github.com/storytold/filmcraft/pull/2133) os blocos compartilhados WGSL de Lumetri, LUTs, curvas, rodas, HSL e máscaras. Não importar o backend Metal/VideoToolbox nem seu contrato de memória por inteiro.
- [ ] Completar as operações GPU ainda ausentes, incluindo Ultra Key e demais efeitos/transições/ajustes que atualmente forçam a camada ou frame inteiro para CPU. Aplicar a mesma regra a títulos, legendas, escalas e conversões de cor.
- [ ] Negociar a cadeia completa antes de ativá-la. Conteúdo sem rota GPU mantém seus dados e apresenta erro explícito, sem omitir efeitos.

**Referência:** [issue #1677](https://github.com/storytold/filmcraft/issues/1677). A PR #1778 altera o algoritmo CPU de Ultra Key e não substitui sua implementação GPU.

**Entrega:** cadeia de pixels GPU até a entrada do codec. A cobertura final deve conferir todos os IDs do registro, não apenas os efeitos ativos do projeto. As PRs #2119/#2233/#1753 não serão importadas como backends paralelos de readback RGBA8.

## 5. Timeline direta, sem exigência de pré-renderização em disco

**Arquivos:** `crates/render/src/{plan.rs,preview.rs}`; `crates/engine/src/previews.rs`; workers de playback, monitor e `crates/ui-egui/src/panels/timeline.rs`.

- [ ] Fazer playback/scrub consumir o pipeline GPU residente, sem depender de previews ProRes gerados por CPU.
- [ ] Tirar planejamento pesado, decode, espera de fences e pré-renderização da thread da interface. Cancelar solicitações antigas ao mover o playhead; limitar cache e filas por bytes e reaproveitar superfícies.
- [ ] Dar prioridade de GPU à apresentação da timeline. Exportações e tarefas de fundo recebem backpressure para não bloquear edição nem esgotar a RAM compartilhada.
- [ ] No modo GPU obrigatório, substituir a previsão legada amarelo/vermelho de “precisa renderizar” por apresentação direta sem essa barra. Isso não marca segmentos artificialmente como previews verdes.
- [ ] Manter falhas reais de conteúdo/dispositivo visíveis pelo mecanismo de erro existente. As cores atuais vêm de uma estimativa estática; removê-las, isoladamente, não corrige travamentos.

**Entrega:** timeline independente do pré-render offline para conteúdo suportado, sem prometer tempo real para cargas superiores à capacidade física.

## 6. Abastecer o encoder AMD com filas limitadas

**Arquivos:** sessões VA-API locais, `crates/export/src/{job.rs,pipeline.rs}` e compartilhamento de recursos GPU.

- [ ] Preservar `RendererPool.capacity` e `Pipeline::render_batch_limit`; manter produtores wgpu no pool e adicionar um único consumidor VA-API dedicado por encoder, ligados por `std::sync::mpsc::sync_channel` limitado a três slots.
- [ ] Reservar bytes antes de alocar. Iniciar com até três frames em voo e reduzir dinamicamente a profundidade se o teto de RAM geral ou o orçamento do heap de vídeo for atingido; bloquear o produtor com backpressure, sem processar pixels na CPU.
- [ ] Manter RAII/propriedade para imagem, FD, fences, superfícies VA e bitstream por slot. Submeter VA-API sem espera após `vaEndPicture`, sincronizar e copiar somente o bitstream do frame mais antigo antes de liberar/reutilizar seus recursos. Preservar ordem PTS, cancelamento, timeout e erro parcial.
- [ ] Registrar depth real da fila, bytes em voo, encode FPS e ocupação do dispositivo. Não prometer 100% fixo nem desativar proteção térmica; escolher apenas parâmetros nativos de throughput que não reduzam qualidade.
- [ ] Sobrepor decode, compute/render e encode por dependências GPU; evitar sincronização bloqueante da fila toda entre frames. Reutilizar do [PR #2119](https://github.com/storytold/filmcraft/pull/2119) o isolamento da espera por submissão onde aplicável.
- [ ] Consultar qualidade/velocidade, GOP, referências e rate control realmente expostos pelo driver. Não presumir que a configuração mais complexa ou o preset mais lento produza maior throughput.
- [ ] Aplicar timeout, cancelamento e descarte seguro de saída parcial sem migrar para software.

**Entrega:** VCN abastecido pelo pipeline GPU, com limites que protegem a APU e a resposta da interface.

## 7. Produzir `.deb` amd64 e arm64 da mesma fonte

**Arquivos:** `packaging/linux/{package.sh,nfpm.yaml}`, helper local `build-deb.sh`, wrappers e empacotamento do worker Vulkan.

- [ ] Unificar o staging local com o mapeamento já existente `x86_64→amd64` e `aarch64→arm64`. O helper atual reaproveita um `.deb` x86_64; substituir essa dependência por staging próprio de cada arquitetura.
- [ ] Compilar GUI, CLI, Whisper/Vulkan e bibliotecas nativas para `x86_64-unknown-linux-gnu` e `aarch64-unknown-linux-gnu`, com builder nativo ARM64 ou toolchain/sysroot ARM64 completos.
- [ ] Manter os builds serializados pelo `diagnostico/goal-20261016-gpu/ram_guard.py`, com um job de compilação, preservando os limites locais de RAM.
- [ ] Declarar dependências e piso glibc/libstdc++ reais de cada build; instalar loaders/bibliotecas por dependência de sistema. Não embutir o driver AMD.
- [ ] Preservar integração Whisper, workers e licenças; deixar modelos, ambientes Python e dados do usuário fora do pacote.
- [ ] Gerar `filmcraft-<versao>-linux-x86_64.deb`, `filmcraft-<versao>-linux-aarch64.deb` e `SHA256SUMS` em diretórios de saída separados.

**Limite ARM64:** arquitetura do pacote não fornece uma GPU AMD. O modo AMD obrigatório exige máquina ARM64 com GPU AMD e interoperabilidade Vulkan/VA-API compatíveis. Outros SoCs precisam de backend próprio; não recebem fallback CPU silencioso nesse modo.

**Entrega:** dois pacotes compilados da mesma fonte. Sem instalação, publicação ou alegação de funcionamento físico ARM64 nesta etapa de planejamento.
