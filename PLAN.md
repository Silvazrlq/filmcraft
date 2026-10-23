###LEIA
[memoria.md](memoria.md): registre pedidos, decisões, mudanças e evidências para retomar sem reler o chat. As decisões atuais registradas ali prevalecem sobre os checkpoints históricos deste plano.

# PLAN.md — FilmCraft: VA-API AMD, HEVC e exportação GPU com zero-copy

**Data-base:** 15/10/2026  
**Projeto:** [storytold/filmcraft](https://github.com/storytold/filmcraft)  
**Alvo:** Linux x86_64 — Debian/Ubuntu/Linux Mint, Arch e AppImage  
**Executor previsto:** Codex / GPT-6.1 Sol High, com Superpowers e até 6 subagentes Luna High conforme independência das tarefas  
**Status:** plano de engenharia; **não comprova alterações, builds ou benchmarks locais**  
**Política de entrega:** **nenhum push, criação de PR ou merge upstream autorizado**.

## 0. Objetivo executivo

Concluir uma contribuição upstream que:

1. **Preserve a implementação já funcional de exportação H.264 por VA-API** e comprove que o mecanismo AMD de vídeo realmente produz os pacotes codificados.
2. **Disponibilize H.265/HEVC na GUI do FilmCraft no Linux** somente quando existir um encoder VA-API compatível e funcional, incluindo `VAProfileHEVCMain` e, quando sustentado ponta a ponta, `VAProfileHEVCMain10`.
3. **Reduza as operações de CPU e a movimentação desnecessária de frames** entre o renderizador `wgpu` e o VA-API, com um caminho de interoperabilidade DRM PRIME/DMA-BUF **realmente validado**, preferencialmente sem readback para memória da CPU.
4. **Controle o consumo de memória em APUs AMD**, limitando a **quatro frames em processamento (in-flight)** por sessão, contabilizando separadamente superfícies de referência, conversão e recursos GPU.
5. **Mantenha a arquitetura aberta para codecs adicionais**, incluindo AV1 **apenas em hardware que anuncie capacidade de encoding**; detectar AV1 para *decode* não significa poder codificá-lo.
6. **Não introduza regressões** em NVENC, software Rust, timeline, exportação, codecs, UI, empacotamento ou licenciamento.

**Regra decisiva:** a prioridade é **encoder HEVC realmente utilizável** e **pipeline mais eficiente comprovado por medições**, não atingir arbitrariamente 90–100% de uso do VCN. Uma porcentagem de utilização isolada não identifica a causa do gargalo.

## 1. Contexto e hipóteses — não confundir com evidência

### 1.1 Máquina e observações relatadas

- **CPU/APU:** AMD Ryzen 5 5600GT, Radeon Graphics integrada (família Cezanne).
- **RAM:** 16 GB DDR4-3200 (2 × 8 GB), compartilhada com a iGPU.
- **Sistema:** Linux Mint, x86_64.
- **Exportação H.264 por VA-API:** informada como implementada e funcional.
- **Observações durante exportação:** aproximadamente **49% de CPU**, **71 °C**, **31% de Video Codec** e **22% de GPU 3D**.
- **Sintoma:** H.265 não aparece como formato disponível na interface Linux.

Contexto técnico anteriormente levantado neste trabalho: render node `/dev/dri/renderD128`, Mesa 25.2.8, H.264 `EncSlice` e HEVC `Main`/`Main10` anunciados no dispositivo AMD; AV1 apenas em decoding. **Revalidar com `vainfo` e no processo real**: suporte anunciado não garante sessão de encoding funcional nem Main10 end-to-end.

### 1.2 Hipóteses a investigar

H1. O caminho de exportação ainda executa `GPU → CPU readback → conversão RGBA/YUV em CPU → upload VA-API`, impondo cópias e esperas.

H2. Decoding, composição de efeitos, conversão de cor e preparação de superfícies consomem mais tempo que o próprio encode.

H3. Execução sequencial/filas curtas deixam o VCN aguardando novos frames.

H4. A interface oculta HEVC porque `Format::Hevc` não possui um `register_format_probe` positivo no Linux, **não** porque falta um enum no UI.

H5. HEVC pode precisar de FFI, configuração de codec, SPS/PPS/VPS, `hvcC`, timestamps, rate control e adaptação do muxer, além de apenas mapear `VAProfileHEVCMain`.

**Nada acima está provado somente pelos percentuais de utilização.** A fase de medição deve confirmar ou descartar cada hipótese.

## 2. Regras upstream e preservação do trabalho existente

**Antes de modificar o repositório**, ler e obedecer:

- `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `docs/contributing.md`.
- `docs/architecture.md`, `docs/adr/0001-platform-ffi.md`, `docs/testing.md`.
- `crates/platform/README.md` e testes existentes.
- `LICENSE-MIT`, `LICENSE-APACHE`, `NOTICE`, `ATTRIBUTION.md`.

**Requisitos não negociáveis:**

- Licença **`MIT OR Apache-2.0`**; preservar copyright, autores, histórico e licenças de dependências.
- **Sem GPL/LGPL/AGPL no código ou no backend de produção.** Não integrar `ffmpeg-next`, libavcodec, x264 ou x265 como dependências do aplicativo. **FFmpeg/ffprobe somente como oráculos externos de testes** e geradores de fixtures, conforme `AGENTS.md`.
- O `unsafe` permitido fica **somente nos módulos FFI autorizados de `crates/platform`**, com `// SAFETY:` em cada bloco e invariantes de propriedade documentados. Não introduzir FFI em `crates/gpu` ou `crates/export` sem uma alteração explícita e aprovada da arquitetura/ADR.
- Rust idiomático, APIs seguras, `Result<T, E>`, RAII, limites para números provenientes de entradas, sem `unwrap`/`expect`/`panic!` no código de produção.
- Preservar o sistema atual de logs (`log`); não migrar globalmente para `tracing`.
- Usar `cargo xtask layers` como proteção contra dependências cíclicas ou inversão de camadas.
- Não fazer alteração não relacionada, não interromper o Whisper, não forçar HEVC na GUI sem encoder real, não quebrar NVENC.

### 2.1 Estado do Git a preservar

O relato anterior indicava em `upstream/` a branch `codex/amd-vaapi-multicodec`, com merge de `origin/pr1256` iniciado por `--no-commit --no-ff` e ainda não concluído. **Antes de agir, executar `git status` e verificar o estado real**. Se o merge continuar pendente, **não abortar, resetar, rebasear nem sobrescrever arquivos sem reconciliar cuidadosamente esse estado**. Preservar a autoria da PR #1256.

Referências de upstream:

- [PR #1256 — Linux VA-API H.264 encode](https://github.com/storytold/filmcraft/pull/1256): aberta na inspeção feita para este plano; verificar novamente antes de contribuir.
- [PR #408 — VA-API decode e H.264/HEVC encode](https://github.com/storytold/filmcraft/pull/408): avaliar implementação e discussão sem copiar código incompatível com a contribuição escolhida.
- [PR #1063 — EncSlice probe e timeout](https://github.com/storytold/filmcraft/pull/1063): já integrada no upstream inspecionado.
- [Issue #30](https://github.com/storytold/filmcraft/issues/30) e [Issue #1058](https://github.com/storytold/filmcraft/issues/1058).

## 3. Mapa dos arquivos reais e fronteiras de integração

| Área | Arquivo(s) atual(is) | Papel previsto |
|---|---|---|
| Inicialização/registro de hardware | `crates/platform/src/lib.rs` | Registrar factory VA-API e *format probe* HEVC/AV1, sem prejudicar NVENC |
| Driver VA-API e FFI | `crates/platform/src/vaapi/va.rs`, `ffi.rs`, `abi_tests.rs` | Capability probe, configuração de sessões, criação/importação de superfícies, checagem ABI |
| H.264 por hardware | `crates/platform/src/vaapi/h264enc.rs` **se presente no merge da #1256** | Reutilizar o encoder funcional, sem novo subsistema paralelo |
| HEVC por hardware | `crates/platform/src/vaapi/hevcenc.rs` **novo, se necessário** | Encoder HEVC, headers, parâmetros de qualidade, perfil e pacotes |
| Exportação e contratos | `crates/export/src/lib.rs`, `crates/export/src/job.rs`, `crates/export/src/pipeline.rs` | `VideoEncoder`, `EncoderFrame`, `FrameRenderer`, `EncodedPacket`, factories, muxing e medição |
| Compositor e readback | `crates/gpu/src/export_renderer.rs`, `crates/gpu/` | Rota atual de GPU, conversão e futura produção de recurso exportável |
| GUI de exportação | `crates/ui-egui/src/panels/export_mode.rs` | Usa `Format::ALL` e `filmcraft_engine::export::available` para habilitar formatos |
| Infraestrutura de CLI/engine | `crates/engine/`, `apps/filmcraft/` | Registro na inicialização, controle CLI/MCP e testes end-to-end |
| Instalação Linux | `packaging/linux/package.sh`, `packaging/linux/nfpm.yaml`, `packaging/linux/` | `.deb`, AppImage e tarball executável em Arch |
| Testes | `crates/platform/tests/`, `crates/gpu/tests/`, `crates/ui-egui/tests/` | Comparações software/hardware, ABI, UI, falhas e stress |

> **Constatação na `main` consultada:** `Format::Hevc` já existe, não há encoder de software HEVC embutido e a UI já itera `Format::ALL`. `filmcraft_export::available(Format::Hevc)` depende de `register_format_probe`. A correção correta começa com **factory + probe HEVC funcional**, não com um `cfg!(target_os = "linux")` na combobox.

> **Outra constatação:** o contrato atual `VideoEncoder::encode(&EncoderFrame)` recebe RGBA em **slice na RAM**, e `FrameRenderer::render` retorna `Image` em CPU. A verdadeira rota zero-copy exigirá uma extensão opt-in desses contratos ou um coordenador de exportação GPU/VA-API. A interface CPU permanece somente para `GpuRendering::Off`; GPU-selected `Auto` and `AmdRequired` must fail closed until the resident route exists.

## 4. Fases de execução

### Fase 0 — Congelar baseline, inventariar capacidades e abrir testes reproduzíveis

**Passos:**

1. Inspecionar `git status`, branch, merge pendente, alterações locais e HEAD; proteger alterações existentes.
2. Ler contratos e código real da #1256 incorporada localmente. Não duplicar H.264.
3. Registrar versão do Rust/Cargo, `wgpu`, Mesa, libva, kernel, RADV, `/dev/dri`, drivers e `vainfo`.
4. Executar `vainfo --display drm --device /dev/dri/renderD128` e salvar saída em `target/bench/`, não publicar dados pessoais ou logs sem revisão.
5. Confirmar H.264 e HEVC `VAEntrypointEncSlice` ou `EncSliceLP`, perfil, RT format, rate control e limite de resolução.
6. Verificar, com ffprobe externo, se o H.264 produzido tem stream codificado, perfil, resolução, timestamps, GOP e duração adequados.
7. Validar se `Format::Hevc` falha na disponibilidade antes do registro ou na criação da sessão. Distinguir os dois casos.
8. Obter export baseline **mesma sequência**, mesmos parâmetros, ao menos três repetições, builds `--release`, mediana e variância.

**Comandos de diagnóstico (não alteram o repo):**

```bash
uname -a
ls -l /dev/dri/
lspci -nnk | grep -A4 -Ei 'VGA|Display|3D'
vainfo --display drm --device /dev/dri/renderD128
RUST_LOG=info,filmcraft_platform=debug,filmcraft_gpu=debug ./target/release/filmcraft
# Monitoramento opcional se as ferramentas estiverem instaladas:
# amdgpu_top   |   radeontop   |   pidstat -u -r -d 1 -p <PID>   |   perf stat ...
```

**Pronto quando:** baseline de H.264 + log de hardware + inventário de codecs/driver e hipótese dominante documentados.

### Fase 1 — Instrumentar os estágios em vez de inferir gargalo por utilização

Instrumentar ou reaproveitar:

- `filmcraft_export::stage_times()` (`Stage::Render`, `Convert`, `Encode`, `Wait`, etc.).
- `filmcraft_gpu::export_renderer::timing` (`submit`, `map_wait`, `convert`, frames).
- `hw_encode_stats()` e perf counters `export.hardware` para comprovar frames em hardware.
- Tempo de decode, efeitos CPU, composição, render GPU, readback, CPU RGB→NV12/P010, upload VA, `vaBeginPicture/vaRenderPicture/vaEndPicture`, espera e escrita de pacote.
- Tempo bloqueado aguardando pool, profundidade de filas, bytes copiados por CPU, buffers alocados, picos de RAM/GTT, timeouts e cancelamentos.

Produzir um relatório por cenário com p50/p95 (por estágio) e tempo de parede. **Não somar tempos de estágios sobrepostos como se fossem tempo total.** Investigar também configurações de exportação com renderização GPU desativada por padrão e se a CLI/UI escolhe corretamente a opção de renderização GPU.

**Pronto quando:** saber quantitativamente se o pior estágio é conversão, readback, decode, composição, upload, sincronização ou encode.

### Fase 2 — HEVC/H.265 funcional ponta a ponta (prioridade de entrega)

1. Reutilizar o `Display` VA-API compartilhado já existente e adicionar consultas de capacidades por **perfil + entrypoint**, não só por nome de GPU.
2. Mapear `VAProfileHEVCMain` (8-bit) e `VAProfileHEVCMain10` (10-bit), `EncSlice`/`EncSliceLP`, `VAConfigAttribRTFormat`, rate control, max dimensions e suporte a packed headers conforme driver.
3. Implementar FFI de `va_enc_hevc.h` e parâmetros requeridos (sequence/picture/slice/misc, coded buffers) em `crates/platform/src/vaapi/ffi.rs`; validar **tamanhos, offsets, enums e bitfields** em `abi_tests.rs`.
4. Criar `EncodeSession` HEVC e um encoder seguro implementando o **trait real** `filmcraft_export::VideoEncoder` (`sample_entry`, `timescale`, `encode`, `flush`). Reaproveitar pool, helpers de libva, logging e RAII.
5. Gerar/validar VPS/SPS/PPS e `hvcC` corretos, PTS/DTS, keyframes, codec configuration, padding/crop, duração e MP4/MOV. Não assumir que os headers produzidos por radeonsi estejam completos; inspecionar o bitstream e rejeitar streams inesperados em vez de criar saída inválida.
6. Para HEVC Main usar entrada que o dispositivo aceita (tipicamente NV12/8-bit); só ativar Main10/HDR quando existir **P010/10-bit funcional e sinalização correta BT.2020/PQ/HLG**, sem perdas silenciosas de HDR.
7. Para H.265, preservar o comportamento do projeto: **não há software encoder HEVC**; ausência de hardware implica formato indisponível/erro claro, não trocar para H.264 sem autorização.
8. Registrar factory HEVC e `register_format_probe(Format::Hevc, ...)` na inicialização Linux. Se Main10 HDR for efetivo, registrar também `register_hdr_probe`.
9. Verificar o `Format::ALL` já existente na UI: com probe verdadeiro H.265 deve ficar habilitado; com probe falso deve ficar indisponível com motivo diagnosticável. Evitar inicialização cara e bloqueante na thread da UI; cachear e/ou antecipar probe em worker.
10. Preservar NVENC em máquinas NVIDIA/híbridas. **A ordem real das factories importa:** `register_encoder` insere na **frente** da lista, portanto definir e testar precedência explicitamente.

#### Trava de capabilities de AV1 (obrigatória antes de registrar AV1)

- **Capability por par `(VAProfile, VAEntrypoint)`, não por codec genérico.** A consulta `vaQueryConfigProfiles` identifica perfis anunciados, mas um perfil AV1 com somente `VAEntrypointVLD` significa **decodificação**, não codificação. Para cada perfil AV1 pertinente (por exemplo `VAProfileAV1Profile0`), consultar `vaQueryConfigEntrypoints` e aceitar como candidato de *encode* **somente** `VAEntrypointEncSlice` ou `VAEntrypointEncSliceLP` anunciados para **aquele mesmo perfil**. Não inferir capacidade de tabelas de PCI ID, geração AMD ou do sucesso de decoding.
- Após encontrar o entrypoint, validar `vaGetConfigAttributes` (RT format, rate control e limites pertinentes), negociação de superfície, `vaCreateConfig` e criação viável de sessão. Falha real, perfil ausente, atributos incompatíveis ou driver sem encoding ⇒ **`Ok(None)`/decline** no probe/caminho específico de VA-API, sem anúncio de suporte. Erro inesperado do driver ⇒ `Err` detalhado na API de diagnóstico e `false` na disponibilidade pública, sem panic.
- O backend VA-API de AV1 deve retornar `None` **antes de alocar superfícies ou criar um encoder** se não existir entrypoint de encoding. O `register_format_probe(Format::Av1, ...)` só é permitido depois de existir encoder AV1 completo, capaz de criar sessão, gerar bitstream válido e muxar corretamente; não basta o *probe* de libva ser positivo.
- Na iGPU Cezanne observada, AV1 foi anunciado apenas para decode: **AV1 VA-API encode = indisponível**. Em notebook híbrido, não ocultar um AV1 NVENC independente caso esse outro backend realmente ofereça encoding; a disponibilidade agregada do `Format::Av1` é o OR dos encoders reais, não um `false` global imposto pela AMD.
- Executar testes com perfis AV1 VLD-only, `EncSlice` válido, `EncSliceLP` válido, atributos inválidos e falha na criação da sessão. Garantir que a GUI não habilite AV1 quando só houver decoder AV1.

**Contrato Rust seguro proposto (pseudocódigo tipado; adaptar aos bindings reais em `va.rs`):**

```rust
// Safe facade: as chamadas libva/unsafe permanecem em crates/platform/src/vaapi/va.rs.
fn probe_av1_encode(display: &VaDisplayHandle) -> Result<Option<EncodeCaps>, VaError> {
    let profile = VaProfile::Av1Main;
    if !display.query_profiles()?.contains(&profile) {
        return Ok(None);
    }
    let entrypoints = display.query_entrypoints(profile)?;
    let Some(entry) = [VaEntrypoint::EncSlice, VaEntrypoint::EncSliceLp]
        .into_iter().find(|entry| entrypoints.contains(entry))
    else {
        return Ok(None); // VLD-only não autoriza exportação AV1.
    };
    let attrs = display.query_encode_attributes(profile, entry)?;
    if !attrs.satisfy_encoder_requirements() {
        return Ok(None);
    }
    if let Err(why) = display.probe_session_creation(profile, entry, &attrs) {
        log::info!("VA-API AV1 encode unavailable: {why}");
        return Ok(None); // sem sessão de encode funcional
    }
    Ok(Some(attrs))
}
```

`VaDisplayHandle`, `VaProfile`, `VaEntrypoint`, `EncodeCaps` e `VaError` no exemplo são abstrações ilustrativas, **não** identificadores já confirmados no código. No nível FFI, mapear aos perfis/entrypoints reais do libva. Para `available(Format::Av1)`, um erro do probe deve produzir indisponibilidade mais log, nunca habilitar a opção por padrão.

#### Precedência obrigatória de factories (NVENC > VA-API > software)

- `filmcraft_export::register_encoder` **usa `insert(0, f)`**: a **última factory registrada é a primeira avaliada**. Registrar VA-API antes de NVENC (ou adotar um registro ordenado, com testes), de modo que a preferência efetiva em Linux x86_64 seja **NVENC funcional → VA-API funcional → encoder Rust disponível**.
- O NVENC não deve monopolizar o fluxo quando ausente/incompatível: seu *factory* declina com `None` e permite a avaliação da factory VA-API. Uma falha de inicialização de NVENC deve ser classificada corretamente (decline vs erro fatal) segundo o contrato real do exportador, sem impedir o fallback para VA-API viável.
- A prioridade é **por formato e configuração**; nunca selecionar H.264 NVENC para uma exportação HEVC/AV1 nem trocar silenciosamente de codec. A preferência por NVENC aplica-se somente quando o dispositivo Nvidia fornece o encoder pedido e aceita a configuração.
- Incluir testes de registro/reordenação idempotente e de seleção em AMD-only, NVIDIA-only, híbrido (dois encoders válidos), NVIDIA indisponível, formato não suportado pelo NVENC e ausência de qualquer encoder.

**Pronto quando:** exportação HEVC Main funcional no host AMD, lida por `ffprobe` e decodificável integralmente, com opção H.265 disponível na GUI e testes de ausência de suporte.

### Fase 3 — Pipeline assíncrono, memória controlada e latência

1. Criar/usar **pool fixo de superfícies de entrada** por sessão e orçamento total para referências/DPB, coded buffers e staging.
2. Aplicar teto inicial de **quatro frames in-flight**, com backpressure antes de produzir frame adicional.
3. Fazer *overlap* controlado render N+1 / encode N / mux N−1 **apenas se sincronização e ownership forem sólidos**.
4. Reutilizar objetos e buffers; evitar `Vec` gigantes por frame, clones desnecessários, `vaCreateSurfaces` contínuo e alocações sem teto.
5. Liberar/reutilizar superfícies somente após fence e término VA-API confirmados. Falha/timeout ⇒ **quarentena**, não devolução cega da superfície ao pool.
6. Garantir abortabilidade: cancelamento de job e `Drop` limpam recursos. Chamadas de driver potencialmente bloqueantes merecem watchdog, sem garantir que uma chamada C travada possa ser interrompida.
7. Testar vídeo longo e sessões consecutivas na APU de 16 GB para ausência de crescimento de memória, deadlock, GPU hang e corrupção da saída.

**Sobre B-frames/low latency:** iniciar HEVC e H.264 com GOP de IDR/P frames, sem B-frames e com pipeline simples, **se o driver aceitar essa configuração**. Consultar capabilities e validar headers. Aumentar complexidade apenas após testes; priorizar throughput da exportação, pois *low-latency* não é sinônimo de encode mais rápido/eficiente em todos os drivers.

**Pronto quando:** não houver fila sem limite, recursos por frame forem reutilizados com segurança e 1080p/4K compatíveis terminarem sem OOM/GPU hang.

### Fase 4 — Zero-copy DRM PRIME/DMA-BUF (projeto experimental até ser comprovado)

**Objetivo real:** eliminar a passagem de pixels por buffers de RAM manipulados pela CPU, **não** eliminar toda transferência física de memória — a APU utiliza RAM compartilhada e uma cópia ou conversão inteiramente na GPU pode ainda ser necessária.

**Rota de implementação recomendada para investigação:**

```text
GPU render plan (wgpu / Vulkan)
  → efeito/composição em GPU
  → conversão GPU RGBA/linear → NV12 ou P010 na cor correta
  → recurso Vulkan com memória externa exportável OU superfície VA exportável
  → DMA-BUF / DRM PRIME + descriptor + ownership + fence explícitos
  → VASurface compatível, no mesmo DRM render node
  → vaBeginPicture / vaRenderPicture / vaEndPicture
  → VA coded buffer → sample entry / MP4 muxer
```

**Duas alternativas para avaliar com prova física:**

- **A. VA-API é proprietário da alocação:** criar superfícies VA; `vaExportSurfaceHandle` com `VA_SURFACE_ATTRIB_MEM_TYPE_DRM_PRIME_2`; importar descritores na Vulkan para render/conversão no recurso partilhado. Verificar limites reais de importação da versão de `wgpu-hal`, sobretudo imagens NV12/multiplanares.
- **B. Vulkan é proprietário da alocação:** criar memória externa DMA-BUF exportável com `VK_EXT_external_memory_dma_buf`/`VK_KHR_external_memory_fd`, e importá-la em `vaCreateSurfaces` com `VASurfaceAttribMemoryType` + `VASurfaceAttribExternalBufferDescriptor`. Validar se o driver aceita os modificadores e layout de imagem do Vulkan para o encoder.

**Cuidados obrigatórios:**

- Não existe um “ponteiro de textura” genérico de `wgpu::Texture` que possa simplesmente ser reinterpretado como `VASurfaceID`. Não inserir casts de ponteiros.
- Examinar versões **exatas** do `wgpu 30`/`wgpu-hal`, seus recursos públicos e *features* de Vulkan; nunca inventar chamadas de exportação/importação.
- Compartilhamento externo requer dispositivo DRM idêntico, DRM fourcc, modifier, stride/offset por plano, tamanho/alinhamento, ownership de FDs e sincronização. **DMA-BUF não sincroniza magicamente GPU e encode.**
- NV12/P010 podem exigir multiplanar; uma API de `wgpu-hal` de **importação single-plane** não comprova suporte a importação/render de NV12 multiplanar.
- FFI/interop inseguro permanece isolado em `crates/platform`, conforme ADR; se o acesso direto ao HAL de `wgpu` exigir `unsafe` fora de sua fronteira permitida, **não contornar** a regra: documentar a necessidade de alteração arquitetural upstream ou manter o caminho intermediário funcional.
- A API de `FrameRenderer::render() -> Image` e `VideoEncoder::encode(EncoderFrame { rgba })` pressupõe CPU. Propor extensão **opt-in** (transporte de frames GPU ou coordenador em camada permitida), preservando os contratos atuais apenas para `GpuRendering::Off` e sem ciclo `gpu ↔ platform ↔ export`.
- `NV12` exige matriz/faixa e downsample de chroma corretos; `P010` para 10-bit, sem fazer *tone-map* HDR invisível.
- Não chamar de “zero-copy” um caminho que execute `map_async`, `readback` de pixels, conversão CPU ou `vaPutImage` com frame em RAM.

#### Blindagem obrigatória: GPU export must fail closed

**Política e autoridade:** DMA-BUF/DRM PRIME multiplanar (NV12/P010) é **experimental**. User's explicit 2026-10-19 requirement forbids CPU fallback anywhere in GPU-selected exports and supersedes this plan's historical bounded-upload allowance. `GpuRendering::Auto` and `AmdRequired` fail closed; `Off` remains explicit CPU reference mode. Failures of `vaCreateSurfaces`/DRM PRIME import, fourcc/modifier, stride/offset/alignment, FD permissions, device compatibility or fences must never trigger CPU rendering, readback/upload fallback, software encoding, panic, hang, premature resource reuse or publication of truncated video.

1. **Negociação antes de usar:** validar capabilities, dispositivo, formato/plano/modifier, FD ownership e método de sincronização. Se faltar requisito ou a tentativa de importação falhar, retornar erro tratável antes de começar o export; nunca selecionar `BoundedCpuUpload`.
2. **Sem recuperação pela CPU:** falha em qualquer estágio encerra a exportação sem reprocessar pixels na CPU, fazer readback/upload ou trocar para software encoder. Reservas, fila limitada, backpressure e liberação RAII continuam necessários para recursos GPU/VA.
3. **Timeout/fence:** no timeout de sincronização externa, interromper **novas submissões DMA-BUF** e marcar os recursos pendentes como **quarentenados**. A mudança do *modo* pode ser imediata, mas o recurso em uso **não pode** ser desmontado/reutilizado enquanto Vulkan ou VA-API ainda possam acessá-lo. Não presumir que uma chamada C bloqueada seja cancelável. Descartar/destruir recursos somente após confirmação de conclusão ou processo/contexto seguro de teardown.
4. **Fronteira de commit de frame:** se houve `vaBeginPicture`/`vaRenderPicture`/`vaEndPicture` ou estado do encoder incerto, **não reenviar cegamente** nem escrever um segundo pacote com o mesmo PTS. Falhar a exportação com erro tratável, removendo o arquivo temporário e reinicializando contexto/muxer conforme contrato antes de qualquer retry explícito.
5. **Saída transacional:** usar saída temporária e conclusão/rename atômicos quando compatível com o exportador existente; erros devem remover ou identificar claramente o arquivo incompleto. Preservar FPS, PTS/DTS, número de frames, perfil, cor e áudio durante a transição. Nunca apresentar exportação corrompida como concluída.
6. **Observabilidade e testes:** registrar modo efetivo (`zero-copy`), motivo/estágio da falha, frames codificados e recursos quarentenados. Injetar falhas de import, modifier, fence timeout, falha após *submit*, cancelamento e perda do dispositivo; cada GPU-selected export deve falhar sem CPU fallback. Separar cobertura mock de aceitação física.

**State machine Rust seguro (interfaces ilustrativas, sem FFI fora de `crates/platform`):**

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum UploadMode { Dmabuf }

#[derive(Debug)]
enum DmabufFailure {
    BeforeEncoderSubmission(String),
    SubmissionStateUnknown(String),
}

// Chamadas reais retornam Result; o bloco de unsafe é encapsulado na camada de plataforma.
fn prepare_gpu_resident(&mut self, frame: FrameId) -> Result<PreparedFrame, ExportError> {
    match self.prepare_dmabuf(frame) {
        Ok(prepared) => Ok(prepared),
        Err(failure) => {
            self.quarantine_unresolved_external_resources();
            Err(ExportError::Encode(format!("GPU-resident export unavailable: {failure:?}")))
        }
    }
}
```

`FrameId`, `PreparedFrame` e métodos do exemplo representam contratos a implementar, não APIs existentes. A distinção `BeforeEncoderSubmission` vs. `SubmissionStateUnknown` continua obrigatória para segurança do bitstream; ambas falham a exportação e nunca habilitam CPU fallback.

**Alternativa segura se bloqueado:** otimizar composição e conversão em GPU + reutilizar um conjunto pequeno de buffers de upload; manter H.264/HEVC VA-API plenamente funcionais, documentando que **zero-copy não foi alcançado**, com plano e testes preparados para evolução.

**Pronto quando:** o caminho experimental comprovar no hardware real ausência de readback/upload de pixels pela CPU, saída equivalente, correção em 1080p/4K, uso estável de memória e recuperação após cancelamento. Caso contrário, declarar claramente “não concluído”.

### Fase 5 — Integração da GUI e comportamento de seleção

1. Confirmar `Format::Hevc` em `crates/export/src/lib.rs` e sua disponibilidade através de `filmcraft_engine::export::available`.
2. Registrar probe HEVC no **mesmo fluxo de startup** das factories de encoder.
3. Evitar custo de inicialização na thread do egui: resultado cacheado de probe ou warmup antecipado; tratar drivers que não inicializam.
4. Testar o formato selecionado tanto por UI como CLI/MCP/control channel e presets serializados.
5. Para H.264, manter `hardware_encoding: Auto/Off` existente; para H.265, selecionar o formato continua sendo o opt-in quando não houver encoder de software.
6. Mensagens de erro explícitas (sem libva, sem permissão do render node, HEVC não suportado, perfil não compatível, restrições HDR/CRF/duas passagens).
7. Se AV1 vier a ser incorporado no futuro, seguir o **mesmo mecanismo por `Format::Av1`** — somente em GPUs com encode real, não habilitar no Ryzen 5600GT pela presença de AV1 decode.

#### Seleção coerente com hardware e regressão híbrida

- Garantir que `register_encoder` e o `register_format_probe` sejam registrados **uma única vez e na ordem correta** no startup Linux, sem que `register_encoder(vaapi::...factory)` registrado depois do NVENC passe involuntariamente à frente por causa do `insert(0, f)`. A ordem final esperada é **NVENC funcional → VA-API funcional → software disponível**. Evitar alterar a precedência por `cfg` de interface; validar no registro e nos testes de factories.
- A combobox deve consultar `filmcraft_engine::export::available(Format::Hevc)` e `available(Format::Av1)`, refletindo a presença de **encoders reais e prontos para uma exportação suportada**, e não apenas decoders. Probe VA-API AV1 **VLD-only** ⇒ factory VA-API retorna `None`, probe VA-API AV1 indisponível e opção desabilitada se nenhum outro backend fornecer AV1 encode. Em hardware híbrido com encoder AV1 NVIDIA real, não aplicar veto global baseado na iGPU AMD.
- Para uma factory NVENC ausente/incompatível, permitir VA-API tomar o mesmo codec se suportado; se ambos declinarem, H.264 usa encoder software, enquanto HEVC/AV1 sem encoder software ficam indisponíveis. Um erro mid-stream deve ser reportado conforme protocolo de exportação, sem troca silenciosa do codec ou de pacotes já escritos.
- Testar explicitamente matriz AMD-only/NVIDIA-only/híbrido, ordem de registro invertida (teste contra regressão), VA-API AV1 apenas decode, HEVC Main positivo, driver sem libva e comportamento uniforme UI/CLI/MCP. O `probe` cacheado não pode bloquear o loop de egui, mas deve ser invalidado/reavaliado com estratégia definida quando houver troca de dispositivo/driver.

**Pronto quando:** UI reflete o backend real, nenhum formato prometido deixa exportação impossível silenciosamente, e selecionar H.265 entrega H.265 no arquivo.

### Fase 6 — Testes de software, físicos, desempenho e regressões

**Matriz mínima:**

| Cenário | Resultado esperado |
|---|---|
| H.264 VA-API, 1080p, CBR e VBR | Vídeo decodificável, timestamps corretos, hardware confirmado |
| HEVC Main, 1080p | Formato habilitado; stream `hevc` com headers e mux válidos |
| HEVC Main, 4K *se o driver permitir* | Encoding real, sem hang/OOM |
| HEVC Main10/P010 *se testável* | 10-bit real, sinalização de cores/HDR válida; não habilitar por suposição |
| AV1 anunciado só em decode | **Nenhum** encoding AV1 anunciado indevidamente |
| NVENC em NVIDIA/híbrido | Prioridade e comportamento preservados |
| Ausência/libva falha/permissão negada | H.264 software; HEVC indisponível com diagnóstico |
| Timeout/device lost/abort | Falha tratada, UI íntegra, sem reutilização de superfície ocupada |
| Repetir exportação longa e abrir/fechar | Sem vazamento relevante ou crescimento não limitado de GTT/RAM |
| Combobox + CLI/MCP | Disponibilidade consistente com as capacidades do encoder |
| Paridade CPU/GPU | Diferenças de cor e geometria dentro de tolerâncias mensuradas |

**Provas físicas:** confirmar saída via `ffprobe`, decodificação integral com `ffmpeg -f null -` *apenas como teste externo*, qualidade por PSNR/SSIM quando comparável, contadores `export.hardware`, log do dispositivo AMD, e medição de `Stage` + medidor VCN. Manter dados agregados/reproduzíveis; não declarar ``GPU busy`` como prova única.

**Benchmark controlado:** três ou mais execuções aquecidas por cenário em `--release`, com arquivo de origem/efeitos fixos, bitrate e resolução equivalentes; registrar **tempo real, FPS, p50/p95 dos estágios, CPU, engine VCN/3D, pico RSS/GTT**, além de antes/depois. Medir cenários 1080p30, 1080p60, 4K30 **somente quando hardware e pipeline suportarem** e exportação longa de pelo menos 10 minutos.

**Alvo de otimização:** queda material de tempo de exportação e/ou tempo de CPU/readback, sem perda de qualidade ou estabilidade; **não definir `% GPU` como gate de aceite**. Documentar regressões mesmo que a utilização de GPU aumente.

**Gates upstream a executar e relatar separadamente:**

```bash
cargo fmt --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
cargo xtask layers
cargo xtask assets
cargo xtask wasm
cargo xtask ci
```

Testes sem hardware devem executar *skip* explícito e registrado; nunca registrar como prova de encode real. Se algum gate falhar na `main` não modificada, comparar com baseline e documentar a falha sem escondê-la.

### Fase 7 — Distribuição e contribuição

- Reutilizar `packaging/linux/package.sh` para `.deb`, `.AppImage` e `.tar.gz` x86_64; o `tar.gz` é caminho portátil para Arch **sem assumir PKGBUILD existente**.
- Manter carregamento dinâmico de `libva.so.2` e `libva-drm.so.2`; drivers Mesa fornecidos pelo sistema, nunca empacotar drivers proprietários como requisito.
- Validar dependências do host, permissões `/dev/dri/renderD*`, X11/Wayland e execução sem libva.
- Não alterar releases/CI para outros sistemas sem necessidade. Preservar `NOTICE`/licenças e autoria do merge #1256.
- Criar commits pequenos e verdes conforme regras upstream; preparar descrição de PR em inglês **sem publicar**.
- Revisar conflito com PR #1256 antes de qualquer submissão futura.

## 5. Exemplos Rust de integração — orientativos, devem ser adaptados à árvore local

Estes exemplos ilustram **contratos, decisões e locais corretos de integração**. Os novos módulos/funções (`hevcenc`, `probe_hevc`, `ExternalFrame`, etc.) são propostas de implementação, **não APIs que já existam na branch `main`**. Compilação depende de implementá-los de acordo com o merge e com o `Cargo.lock` reais.

### 5.1 Registro de HEVC — `crates/platform/src/lib.rs`

```rust
// Trecho a integrar no register() Linux, depois de implementar hevcenc.
// Registrar factories de forma a preservar explicitamente a prioridade do NVENC:
#[cfg(target_os = "linux")]
{
    // Esta factory deve retornar None quando não suporta o codec/configuração.
    filmcraft_export::register_encoder(vaapi::hevcenc::factory);
    // O `register_encoder` atual insere cada factory no INÍCIO da lista.
    // Rever a ordem junto ao registro de nvenc::export::factory.

    filmcraft_export::register_format_probe(
        filmcraft_export::Format::Hevc,
        vaapi::hevcenc::available, // fn() -> bool cacheado e validado
    );

    // Registrar somente após provar P010 + Main10 + HDR end-to-end:
    // filmcraft_export::register_hdr_probe(
    //     filmcraft_export::Format::Hevc,
    //     vaapi::hevcenc::hdr_available,
    // );
}
```

**Ponto de revisão:** uma factory HEVC não deve dizer `Some(Ok(...))` se a criação de sessão falhar. `available()` precisa refletir capacidade **e sessão efetivamente criável**, sem bloquear cada redesenho do egui. Ao combinar NVENC e VA-API, escrever teste para a ordem final das factories.

### 5.2 Capacidade de HEVC e AV1 — `crates/platform/src/vaapi/`

```rust
// Tipos seguros de intenção; bindings C e consultas libva ficam em va.rs/ffi.rs.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VaEncodeProfile {
    H264Main,
    H264High,
    HevcMain,
    HevcMain10,
    Av1Main,
}

#[derive(Debug, Clone, Copy)]
pub struct EncodeCaps {
    pub profile: VaEncodeProfile,
    pub width_max: u32,
    pub height_max: u32,
    pub supports_cbr: bool,
    pub supports_vbr: bool,
    pub supports_nv12: bool,
    pub supports_p010: bool,
}

// Interface proposta: a implementação checa vaQueryConfigProfiles,
// vaQueryConfigEntrypoints, vaGetConfigAttributes, vaQuerySurfaceAttributes
// e tenta criar sessão pequena para o formato/driver.
pub fn detect_encode_caps(
    display: &VaDisplayHandle,
    profile: VaEncodeProfile,
) -> Result<Option<EncodeCaps>, VaError> {
    display.query_encoder_capabilities(profile)
}
```

`VaDisplayHandle`, `VaError` e `query_encoder_capabilities` são **abstrações a criar ou adaptar**, não nomes garantidos no repositório. Uma tabela de mapeamento interno pode usar `ffi::VAProfileHEVCMain`, `ffi::VAProfileHEVCMain10`, `ffi::VAEntrypointEncSlice` e `ffi::VAEntrypointEncSliceLP` nos módulos FFI. O bitmask de atributos deve ser **consultado**, não assumido a partir do fabricante.

### 5.3 Pool rígido de slots — Rust seguro, sem libva no código consumidor

```rust
use std::sync::{Condvar, Mutex, PoisonError};
use std::time::{Duration, Instant};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Slot { Free, InFlight, Quarantined }

#[derive(Debug)]
pub enum PoolError { Timeout, NoUsableSlot }

pub struct SurfacePool {
    slots: Mutex<[Slot; 4]>,
    changed: Condvar,
}

impl SurfacePool {
    pub fn new() -> Self {
        Self { slots: Mutex::new([Slot::Free; 4]), changed: Condvar::new() }
    }

    pub fn acquire(&self, timeout: Duration) -> Result<Lease<'_>, PoolError> {
        let deadline = Instant::now().checked_add(timeout).ok_or(PoolError::Timeout)?;
        let mut slots = self.slots.lock().unwrap_or_else(PoisonError::into_inner);
        loop {
            if let Some(index) = slots.iter().position(|state| *state == Slot::Free) {
                slots[index] = Slot::InFlight;
                return Ok(Lease { pool: self, index, synced: false });
            }
            if slots.iter().all(|state| *state == Slot::Quarantined) {
                return Err(PoolError::NoUsableSlot);
            }
            let remaining = deadline.saturating_duration_since(Instant::now());
            if remaining.is_zero() { return Err(PoolError::Timeout); }
            let result = self.changed.wait_timeout(slots, remaining);
            slots = match result {
                Ok((lock, _)) => lock,
                Err(poison) => poison.into_inner().0,
            };
        }
    }
}

pub struct Lease<'a> {
    pool: &'a SurfacePool,
    index: usize,
    synced: bool,
}

impl Lease<'_> {
    pub fn index(&self) -> usize { self.index }

    // Chamar SOMENTE após fence Vulkan + conclusão VA-API confirmados.
    pub fn mark_completed(&mut self) { self.synced = true; }
}

impl Drop for Lease<'_> {
    fn drop(&mut self) {
        let mut slots = self.pool.slots.lock().unwrap_or_else(PoisonError::into_inner);
        slots[self.index] = if self.synced { Slot::Free } else { Slot::Quarantined };
        self.pool.changed.notify_one();
    }
}
```

**Invariante crítica:** `mark_completed()` é chamado **somente** depois de sincronização verdadeira. No caso de GPU perdida ou timeout, o slot fica em quarentena para não reutilizar memória ainda em uso. Este exemplo limita **slots de frames**, não o número total de superfícies VA (referências, reconstruções, coded buffers), que exigem orçamento próprio. Para produção, associar cada slot a um recurso real, adicionar cancelamento e limites de alocação; não converter watchdog da fila em promessa de interrupção segura de chamadas C.

### 5.4 Fronteira proposta para transporte de frames de GPU

```rust
// Interface ilustrativa na camada de coordenação permitida — NÃO representa
// uma API existente de wgpu 30 e não deve introduzir dependência circular.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FrameTransport {
    CpuRgba,
    GpuDmabuf,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TransferDecision {
    UseDmabuf,
    FailExport,
}

pub fn choose_transfer(
    drm_device_matches: bool,
    supports_external_memory: bool,
    compatible_fourcc_and_modifier: bool,
    synchronization_supported: bool,
) -> TransferDecision {
    if drm_device_matches
        && supports_external_memory
        && compatible_fourcc_and_modifier
        && synchronization_supported
    {
        TransferDecision::UseDmabuf
    } else {
        TransferDecision::FailExport
    }
}
```

A implementação concreta de `GpuDmabuf` exigirá descritor RAII com `OwnedFd`, planos, offsets, pitches, DRM modifiers, sincronização explícita, importação/uso seguro e vida útil da imagem. Não transferir um `wgpu::Texture` por pointer cast. As chamadas `vaCreateSurfaces`/`vaExportSurfaceHandle` e qualquer `unsafe` exigido ficam atrás de uma API segura na camada FFI autorizada. Se wgpu 30 impedir o caminho sob as regras do upstream, retornar erro para GPU-selected exports; `GpuRendering::Off` continua disponível como CPU reference explícita.

### 5.5 Exemplo de factory HEVC: contrato verdadeiro do FilmCraft

```rust
use filmcraft_export::{ExportSettings, Format, VideoEncoder};
use filmcraft_time::FrameRate;

// Exemplo de forma: `HevcEncoder::new` e `try_config` são APIs a implementar.
pub fn factory(
    format: Format,
    width: u32,
    height: u32,
    rate: FrameRate,
    settings: &ExportSettings,
) -> Option<filmcraft_export::Result<Box<dyn VideoEncoder>>> {
    if format != Format::Hevc { return None; }

    let config = match try_config(width, height, rate, settings) {
        Ok(config) => config,
        Err(reason) => {
            log::info!("VA-API HEVC declined: {reason}");
            filmcraft_export::note_hw_encode_declined();
            return None;
        }
    };

    // A fábrica do formato HEVC retorna erro de exportação se a sessão falhar
    // e nenhum outro encoder de HEVC for selecionado; não converte para H.264.
    Some(HevcEncoder::new(config).map(|enc| Box::new(enc) as Box<dyn VideoEncoder>))
}
```

**Diferenciar duas situações:** configuração **não suportada** (`None`, permitindo outras factories) e sessão que foi aceita mas **falhou** (`Some(Err(...))`, comportamento a harmonizar com o pipeline real). Rever se a factory deve `None` em erro de abertura para permitir outro hardware compatível em máquinas híbridas, sem ocultar a razão no log. `try_config` deve rejeitar corretamente CRF/duas passagens/HDR não suportados e dimensões inválidas.

## 6. Decisões técnicas a resolver antes de iniciar zero-copy

| Pergunta | Decisão por evidência |
|---|---|
| O renderizador de exportação da GUI usa a GPU? | Confirmar `GpuRendering` real, medição do compositor e frames GPU vs CPU |
| A mesma GPU atende Vulkan e VA-API? | Comparar DRM render node/PCI e adapter; sem isso não prometer zero-copy |
| Driver aceita DMA-BUF NV12/P010 importado? | Consultar `vaQuerySurfaceAttributes` e fazer teste mínimo real |
| `wgpu-hal` v30 suporta criar/importar o recurso necessário? | Ler API exata; testar layout/modifier; não inferir pelo Vulkan subjacente |
| Quem aloca o frame externo? | Escolher VA-owned ou Vulkan-owned mediante experimento pequeno |
| Qual primitive de sincronização? | Definir espera/fence com timeout e comprovar ownership/lifetime |
| Como não quebrar camadas/`unsafe`? | Revisar ADR e colocar FFI só no local permitido; não improvisar |
| HEVC Main10/HDR é suportado? | Só habilitar com P010, bitstream e sinalização de cor validados |
| AV1 encode disponível neste Ryzen? | Conforme observação anterior, **não**; testar indisponibilidade, não inventar suporte |

## 7. Trabalho paralelo sugerido (Superpowers)

O Sol High é responsável por arquitetura, revisão de FFI/sincronização, integração e gates. Até seis Luna High em worktrees isoladas e `CARGO_TARGET_DIR` individual:

1. **Luna A — baseline/perf:** stage timings, logs, device probes, benchmark e testes de hipótese.
2. **Luna B — HEVC VA-API:** FFI, perfis, configuração e sessões, headers e ABI.
3. **Luna C — export/mux:** VideoEncoder HEVC, sample entry/hvcC, packetização e regressões.
4. **Luna D — memória/fila:** pool fixo, budget, cancelamento, timeout, RAII e stress.
5. **Luna E — GPU/DMA-BUF:** análise wgpu 30, prova de conceito interop, sincronização e fallback seguro.
6. **Luna F — GUI/packaging/testes:** format probe, UI, Debian/AppImage/Arch, validação do ciclo completo.

Agentes não devem editar simultaneamente os mesmos arquivos. Solicitar interfaces/contratos mínimos antes de distribuir alterações. **HEVC funcional e diagnóstico de gargalo precedem a integração zero-copy experimental.**

## 8. Critérios finais de aceite e relatório de saída

**P0 (indispensáveis):**

- [ ] H.264 AMD hardware mantido e comprovado com export físico válido.
- [ ] HEVC Main AMD disponível na GUI **e exportando** arquivo HEVC válido no hardware com capacidade confirmada.
- [ ] `available(Format::Hevc)` corresponde a capacidades e sessão reais.
- [ ] NVENC e software preservados; falhas retornam erro/fallback correto sem UI travar.
- [ ] Pool com teto de 4 frames in-flight e orçamento completo, sem crescimento ilimitado.
- [ ] Testes físicos, regressões e gates realizados (falhas/limitações documentadas).
- [ ] Nenhum push/PR; autoria e licença preservadas.

**P1 (otimização condicionada a prova):**

- [ ] Comparação antes/depois por estágio evidencia melhoria e identifica novo gargalo.
- [ ] Pipeline GPU→VA elimina readback/upload CPU **se** interop for tecnicamente suportado e passar nas provas.
- [ ] Se bloqueado, caminho VA com upload bounded permanece funcional e a limitação é explicitamente declarada.
- [ ] HEVC Main10/HDR só se validado; AV1 e demais codecs continuam extensíveis por capability probe.

**Relatório final, em inglês para preparação upstream (mas sem envio):** resumo, design/ADR, arquivos alterados, formato/perfis testados, tabela de benchmarks com condições, saída `vainfo`, evidência `ffprobe`, contadores de hardware, resultados dos gates, impacto na memória, limites conhecidos, créditos e pontos para revisão.

**Definição de concluído:** não basta o H.265 aparecer na combobox ou a GPU exibir maior porcentagem de utilização; é necessário que o arquivo **seja HEVC de fato**, que a aceleração tenha sido utilizada e que a melhoria de transferência/processamento esteja sustentada por resultados replicáveis sem regressões.

## 9. Referências técnicas e do código

- [FilmCraft upstream](https://github.com/storytold/filmcraft)
- [FilmCraft `AGENTS.md`](https://github.com/storytold/filmcraft/blob/main/AGENTS.md)
- [FilmCraft `docs/adr/0001-platform-ffi.md`](https://github.com/storytold/filmcraft/blob/main/docs/adr/0001-platform-ffi.md)
- [FilmCraft `crates/platform/src/lib.rs`](https://github.com/storytold/filmcraft/blob/main/crates/platform/src/lib.rs)
- [FilmCraft `crates/export/src/lib.rs`](https://github.com/storytold/filmcraft/blob/main/crates/export/src/lib.rs)
- [FilmCraft `crates/gpu/src/export_renderer.rs`](https://github.com/storytold/filmcraft/blob/main/crates/gpu/src/export_renderer.rs)
- [FilmCraft `crates/ui-egui/src/panels/export_mode.rs`](https://github.com/storytold/filmcraft/blob/main/crates/ui-egui/src/panels/export_mode.rs)
- [libva: `va.h` — perfis, entrypoints e atributos](https://github.com/intel/libva/blob/master/va/va.h)
- [libva: `va_drmcommon.h` — DRM PRIME external descriptors](https://github.com/intel/libva/blob/master/va/va_drmcommon.h)
- [libva: `va_enc_hevc.h` — headers/parâmetros HEVC](https://github.com/intel/libva/blob/master/va/va_enc_hevc.h)
- [wgpu-hal Vulkan API documentation](https://wgpu.rs/doc/wgpu_hal/vulkan/struct.Device.html)

---

**Nota de confiança:** este plano deriva dos contratos vistos no `storytold/filmcraft` público e dos resultados de hardware **informados pelo usuário**. Não houve leitura ou edição do checkout privado neste passo. Na execução, revalidar todos os caminhos e contratos em `upstream/` após integrar a PR #1256 e antes de implementar cada exemplo.
