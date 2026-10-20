# Plan: `.superpowers/sdd/2026-10-17-amd-gpu-resident-debian-arm64/plan.md` — AMD GPU-resident Debian ARM64

# Progress checkpoint — official v0.9.0 migration

Date: 2026-10-18

- Official source commit established: `4a69a038d32761f604b3c7e4845b21fb40b3cbe4` (`Release 0.9.0`); source extracted to `filmcraft-0.9.0-official/`.
- Migration analysis: [`diagnostico/goal-20261018-release09/REPORT.md`](../../../diagnostico/goal-20261018-release09/REPORT.md).
- Do not overwrite upstream renderer-pool fix `8309f21a6c3f34ddf190af7fd9bfd913053a1fd5` or its `crates/export/tests/renderer_reentrancy.rs` regression test. Merge local export changes by hunks while preserving the capacity bound.
- Migration worktree: `filmcraft-0.9.0/`, branch `codex/local09-amd-resident`, based on official commit `4a69a038d32761f604b3c7e4845b21fb40b3cbe4`. Port recorded in [`filmcraft-0.9.0/PORT-REPORT.md`](../../filmcraft-0.9.0/PORT-REPORT.md).
- Port includes local Whisper/transcription UI and backend, export RAM/output safeguards, VA-API H.264/HEVC, NV12/DMA-BUF groundwork, packaging, docs, and all 15 paths reported as untracked in 0.8. `RESTORE-MANIFEST.md` is carried into the new tree. No local 0.8 untracked paths are missing.
- Renderer safety retained: `RendererPool.capacity`, `Pipeline::render_batch_limit`, bounded `job::batch_len`, and `renderer_reentrancy.rs` remain present.
- Lightweight checks passed: `cargo metadata --locked --no-deps --format-version 1`; `cargo fmt --all --check`; `git diff --check`; `bash -n packaging/linux/build-deb.sh`. Invoking `build-deb.sh` without inputs exits 2 with its expected missing-input message after switching its shebang to Bash for `BASH_SOURCE` compatibility.
- Root's Naga validator reported all three checked WGSL files valid (exit 0, 0.09 s): main NV12 shader and timeline transition shaders. This is source validation only.
- Final staged snapshot: `diagnostico/goal-20261018-release09/source-0.9-local.patch` (424 KiB, 8,509 lines), SHA-256 `924fc027ae3943ab8678b9364d1c0a475932623c1904c7a4707d1178f1bbfb93`.
- Two x86 release GUI/CLI builds reached compilation and were stopped at the RAM guard's 83% threshold (83.032%, then 83.007%); neither produced compiler diagnostics. The second run applied `codegen-units=256` only to `filmcraft-prores`, but host RAM started at 80.006% due to external `pixz` activity. Do not interrupt that process. Resume only when available RAM is at least 4.5 GiB and user/root releases resource slot.
- No completed Cargo build, tests, benchmarks, package build, install, GUI run, hardware encode, or runtime validation. (Superseded by the checkpoint below: builds, tests and a hardware encode now passed.) AMD GPU-resident mode still returns unsupported because NV12/DMA-BUF work is not connected to the export encoder.
- GrillMe decisions (2026-10-18): support AMD integrated/discrete IDs `0x1002`; negotiate Vulkan Video only when queue/profile/format capabilities exist, otherwise same-device VA-API; permit GPU→GPU copies but never pixel readback in required mode; max 3 owned frames with dynamic backpressure; retain 0.9 RendererPool and add a dedicated VA encode consumer; synchronize/reuse slots only after bitstream retirement; RAM ceiling 90% for runtime; maximize useful work without fixed 100% occupancy or disabling thermal controls. Full registered effects/transitions remain the goal.
- Plan and ADR updated with these decisions. No queue/slot/thread implementation exists yet; Tasks 2–6 remain open.
- Plan Task 1 (canonical 0.9 source and local port) is complete. Tasks 2–6 remain open; no resident path or packaging task is marked complete.

# Progress checkpoint — first build, test and hardware evidence

Date: 2026-10-18 (later)

- Cargo builds now complete on this host with `-j 4` (the earlier RAM-guard stops were at 83%: this run kept RAM under the guard). Verified: `cargo check -p filmcraft-export --lib` exit 0; `cargo test -p filmcraft-platform -j 4` exit 0 with 84 lib tests and every integration suite passing, including the real VA-API H.264/HEVC export suites; `cargo xtask layers` reports `layers: ok`.
- Backend negotiation (subagent 1) Tasks 1–4 are implemented and their focused tests pass: `cargo test -p filmcraft-platform --lib amd_backend` 10/10, `cargo test -p filmcraft-export --lib amd_required` 2/2, `cargo test -p filmcraft-engine --lib export` 55/55 (including the admission tests). `GpuRendering::AmdRequired` reaches host admission and then fails closed with `Unsupported`, as the plan requires until frames are wired through.
- Resident handoff fixed and proven on hardware: `VaH264Encoder::resident`/`VaHevcEncoder::resident` and `coded_size()` added; `encode_gpu_nv12` in both encoders now copies the driver's coded size (1920x1088 for 1080 lines) instead of the visible size, which rejected every unaligned picture.
- New hardware test `crates/platform/tests/vaapi_gpu_nv12.rs` passes on the AMD RADV RENOIR adapter: a GPU NV12 storage buffer is copied into the VA encode input surface through imported DMA-BUF planes, the submit is awaited, and the two pictures come back as IDR and non-IDR NAL units, with no CPU pixel path. Evidence: [`diagnostico/goal-20261018-gpu-nv12/REPORT.md`](../../../diagnostico/goal-20261018-gpu-nv12/REPORT.md).
- Still open: the three-slot queue and dedicated VA consumer (async-three-slot Tasks 1–5), the `AmdRequired` export wiring, timeline residency, effect/transition catalog GPU coverage, and the ARM64 package. No timing, benchmark or aarch64 evidence yet.

# Progress checkpoint — Task 5 DMA-BUF interop preparation (secondary archival copy)

Canonical task ledger: [`filmcraft-0.9.0/.superpowers/sdd/PLAN/progress.md`](../../../filmcraft-0.9.0/.superpowers/sdd/PLAN/progress.md). Use it for current Task 5 status and gates; this dated file retains earlier checkpoint history.

Date: 2026-10-18

- Task 5 remains **pending**. Preflight was read-only; no code, build, test, package or hardware claim was added.
- Route decision: VA-API is the only encoder. Vulkan/wgpu renders and imports resources on the exact same DRM render node; Vulkan Video remains diagnostic only. Older ADR wording is superseded by the master-plan override.
- Existing bridge is partial: `crates/platform/src/vulkan_import.rs` imports two single-plane NV12 layers from VA encode input and waits on the exact wgpu `SubmissionIndex` before VA consumes them. It does not provide a generic surface lease or decode-surface GPU read completion.
- Blockers before implementation: freeze the shared lease/completion contract with Task 6; expose complete object/plane identity and validated layout; negotiate format/modifier/import support; guarantee safe FD/surface lifetime through GPU and VA completion. Never introduce CPU pixel readback in `AmdRequired`.
- Next gates: complete `.superpowers/sdd/PLAN/task-5-brief.md`; review and agree shared contract with Task 6; then implement in TDD order (layout/ownership/sync rejection tests first), synthetic lifecycle/failure tests next, hardware same-node decode→GPU→encode acceptance last. Keep `AmdRequired` fail-closed until integrated proof.
