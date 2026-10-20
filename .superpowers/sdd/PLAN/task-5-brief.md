# Task 5 Brief: DMA-BUF Interoperability

## Goal

Connect AMD VA-API decoded/render surfaces to the Vulkan/wgpu renderer and VA-API encoder without moving decoded or composited video pixels through CPU memory. VA-API is the only encoder. Renderer and encoder must use the exact same DRM render node; unsupported identity, format, modifier, layout or synchronization fails closed.

## Current contracts and gaps

- `filmcraft-0.9.0/crates/platform/src/vaapi/va.rs`: `ExportedDmaBuf<'a>` holds object FDs as `OwnedFd` and borrows the VA session. `ExportedPlane` exposes a borrowed FD, object size, modifier, layer format, offset and pitch. `plane()` resolves `object_index` internally but does not return it.
- VA surface export calls `vaSyncSurface` before export. This completes VA writes before GPU reads. No completion token currently prevents decoder reuse while a GPU read is still in flight.
- `filmcraft-0.9.0/crates/platform/src/vulkan_import.rs`: current import supports the encoder's two-layer, single-plane NV12 layout (R8 + GR88). It imports cloned FDs through wgpu-hal and waits for an exact `wgpu::SubmissionIndex` before VA encode. It is GPU-to-GPU copy, not shared-allocation zero-copy.
- `filmcraft-0.9.0/crates/gpu/src/export_renderer.rs`: renderer can expose its exact wgpu adapter/device/queue; NV12 output is currently a GPU buffer plus `SubmissionIndex`, not a leaseable GPU frame.
- `filmcraft-0.9.0/crates/frame/src/lib.rs`: `VideoFrame` stores CPU pixel vectors. Preserve existing callers; strict mode must avoid this boundary for decoded/composited video.
- `filmcraft-0.9.0/crates/export/src/{job.rs,pipeline.rs}`: `AmdRequired` still returns `Unsupported` before pipeline execution. Keep this fail-closed until end-to-end evidence passes.

## Required shared contract

Before implementation, agree this boundary with Task 6. Do not edit shared public interfaces concurrently.

1. A validated immutable descriptor records exact `DrmNodeId`, dimensions/fourcc, objects (object identity, size, modifier, owned or borrowed FD boundary), and planes (object index, format, offset, pitch, dimensions).
2. An opaque, move-only RAII surface lease retains VA session/surface and all FDs/imported textures until final retirement. It carries PTS and coded dimensions/layout.
3. Expose two distinct opaque milestones. `producer_ready` represents completion of the exact wgpu `SubmissionIndex` or supported fence; await it before any VA consumer reads the resource. `retired` represents completion of every GPU and VA consumer; only this milestone permits releasing/reusing the lease or slot. Never treat producer readiness as retirement.
4. Task 5 owns both milestone operations, their synchronization semantics and the platform resources. Task 6 forwards/observes both opaque values, owns ring slot state/order/backpressure, and retains the lease/reservation until `retired`; it must not recreate sync/lifetime logic.
5. Public APIs remain safe and return `Result`. Keep HAL/FFI and justified `unsafe` inside `crates/platform`. Keep Vulkan Video diagnostic-only; Vulkan/wgpu is renderer/importer, VA-API is encoder. Task 6 owns the bounded channel/ring; Task 5 exposes an API consumable by it and does not create the channel.

## TDD and implementation order

1. Add pure synthetic tests for descriptor validation: padded stride, non-contiguous offsets, multiple objects, plane-to-object mapping, supported modifier and odd dimensions only where format permits. Reject overflow, invalid indices, undersized objects, invalid alignment, dimensions and unsupported format/modifier.
2. Add ownership tests: each FD closes once; partial import failure closes remaining FDs; leases keep surface/session alive; no surface reuse before all consumer completions. Test cancellation, timeout, device loss and partial teardown.
3. Add synchronization tests with an instrumented/mock boundary: exact `producer_ready` completion precedes consumer access; `retired` follows all GPU+VA consumers and alone permits release/reuse; timeout quarantines in-flight resources; strict failures never call CPU map/readback/upload.
4. Implement validated descriptor extraction and capability intersection for the exact same node. Import compatible planes in the export renderer's wgpu device. Permit logged GPU-to-GPU copies; reject missing format/modifier/sync support.
5. Wire decode surface leases through composition to VA-API input surfaces without constructing CPU pixel-backed `VideoFrame` in strict mode. Keep `AmdRequired` fail-closed until this path is connected.
6. Run focused synthetic tests and layer/unsafe checks after implementation. Hardware acceptance is a separate gate, not implied by these tests.

## Task 6 dependency and parallel boundary

Task 6 owns the three-slot producer/consumer queue and ring state. Task 5 owns VA-API worker primitives, lease ownership and both `producer_ready`/`retired` semantics. Task 5 must freeze the safe API before Task 6 binds ring state to it. Safe parallel work is limited to isolated pure descriptor/layout tests or read-only analysis. Do not concurrently modify `vulkan_import.rs`, `vaapi/va.rs`, shared lease types, `frame` contracts, or export callers while the contract is unsettled.

The three-slot limit applies to transfer leases in flight in Task 6's ring, not persistent codec DPB. Never cap required DPB or reduce quality. Count DPB, input/reconstruction surfaces, buffers and textures toward the 90% RAM ceiling; reduce ring depth/backpressure or fail closed if the complete budget cannot fit.

## Hardware acceptance

On AMD `vendor_id=0x1002`, prove renderer Vulkan and VA-API use the exact same DRM node (and BDF when available). Record RADV/Mesa/libva versions, codec/profile, fourcc, modifier, per-plane object/offset/stride, import-versus-copy mode, queue depth and memory. Verify exact `producer_ready` before consumer access and separate `retired` only after all GPU+VA consumers finish; then verify VA decode surface reuse is blocked until retirement. Run short decode→effects→encode for H.264 and HEVC Main where supported. Repeat backpressure, cancellation and injected failure/device-loss. Confirm no CPU pixel readback and no early FD/surface/texture release. Do not call a GPU copy zero-copy.

## Upstream scout

- No compatible upstream PR identified for this Linux VA-API/wgpu same-node lease and synchronization contract.
- PR #2193 uses readback and DPB+3; its readback conflicts with strict residency. The ring's three-slot cap is not a DPB cap; preserve codec-required DPB and count its memory in the 90% budget.
- PRs #152 and #1021 target Windows paths; they do not supply the Linux VA-API bridge.
- PR #1753 uses readback; it is not compatible with strict residency.

## Status

Pending preparation/review. No implementation, build, test, package or hardware acceptance is claimed by this brief.
