# Host VA-API capability preflight — 2026-10-18

## Scope and command

Read-only capability probe on the AMD render node. No Vulkan Video, build, test, application session, encode, or export was run.

```sh
rtk vainfo --display drm --device /dev/dri/renderD128 --all
```

Exit status: `0`.

## Node and driver

- Render node: `/dev/dri/renderD128` (the only `/dev/dri/renderD*` present); mode `660`.
- Sysfs device: `/sys/devices/pci0000:00/0000:00:08.1/0000:08:00.0`.
- Sysfs PCI IDs: vendor `0x1002`, device `0x1638`; subsystem vendor `0x1002`, subsystem device `0x1636`.
- `lspci` identifies `08:00.0` as AMD Cezanne [Radeon Vega Series / Radeon Vega Mobile Series] `[1002:1638]` (rev c9).
- libva opened `/usr/lib/x86_64-linux-gnu/dri/radeonsi_drv_video.so`; driver initialization succeeded (`__vaDriverInit_1_20`).
- VA-API `1.20` (libva `2.12.0`); Mesa Gallium driver `25.2.8-0ubuntu0.24.04.4`, reported as AMD Radeon Graphics (`radeonsi`, `renoir`, ACO, DRM 3.64, kernel `6.17.0-42-generic`).
- Installed runtime packages: `libva2 2.20.0-2ubuntu0.2`, `libva-drm2 2.20.0-2ubuntu0.2`, `mesa-va-drivers 25.2.8-0ubuntu0.24.04.4`.

## Requested profile capabilities

`vainfo --all` reported the following profile/entrypoint pairs and attributes:

| Profile | Entrypoint | RTFormat | Rate control | Max picture dimensions |
|---|---|---|---|---|
| H.264 Main | VLD (decode) | YUV420 | Not reported for VLD | 4096 × 4096 |
| H.264 Main | EncSlice (encode) | YUV420 | CBR, VBR, CQP | 4096 × 4096 |
| H.264 High | VLD (decode) | YUV420 | Not reported for VLD | 4096 × 4096 |
| H.264 High | EncSlice (encode) | YUV420, YUV420_10, YUV420_10BPP | CBR, VBR, CQP | 4096 × 4096 |
| HEVC Main | VLD (decode) | YUV420 | Not reported for VLD | 8192 × 4352 |
| HEVC Main | EncSlice (encode) | YUV420 | CBR, VBR, CQP | 4096 × 4096 |

For each requested encode profile, `vainfo` also reported one maximum slice, 32 supported quality levels, and `multiple_pass=0` in `VAConfigAttribMaxFrameSize`.

## Memory snapshot

`/proc/meminfo` reported `MemAvailable: 6024356 kB` (about 5.75 GiB) during this preflight.

## Result boundary

This establishes a successful VA-API capability probe on the PCI device correlated to `/dev/dri/renderD128`, including the requested H.264 and HEVC encode entrypoints and advertised attributes. It is not application acceptance: no app session, frame submission, DMA-BUF import/export or interop, actual encode, playback, sustained run, or file export was exercised. Runtime use and output quality remain unverified.
