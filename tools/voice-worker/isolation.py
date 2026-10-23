"""CPU vocal isolation for FilmCraft audio transcription."""

import argparse
import os
import signal
import sys
import tempfile
import wave
from pathlib import Path

OUTPUT_RATE = 16_000
MAX_INPUT_SECONDS = 10 * 60
MAX_INPUT_BYTES = 128 * 1024 * 1024


def _load_runtime():
    import numpy as np
    import torch
    from demucs import pretrained
    from demucs.apply import apply_model
    from demucs.audio import convert_audio

    return np, torch, pretrained.get_model, apply_model, convert_audio


def isolar_voz(origem: Path, destino: Path) -> Path:
    """Write isolated vocals as mono PCM16/16 kHz WAV, preserving duration."""
    origem, destino = Path(origem), Path(destino)
    if origem.resolve() == destino.resolve():
        raise ValueError("source and destination must not be the same file")

    try:
        with wave.open(str(origem), "rb") as wav:
            channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
            frames = wav.getnframes()
            if wav.getcomptype() != "NONE" or width != 2:
                raise ValueError("input must be uncompressed PCM16 WAV")
            if channels not in (1, 2) or rate <= 0 or frames <= 0:
                raise ValueError("input must have audio, positive sample rate, and 1 or 2 channels")
            if frames > rate * MAX_INPUT_SECONDS:
                raise ValueError("input exceeds 10-minute isolation limit")
            if frames * channels * width > MAX_INPUT_BYTES:
                raise ValueError("input exceeds 128 MiB isolation limit")
            raw = wav.readframes(frames)
    except wave.Error as exc:
        raise ValueError(f"invalid WAV input: {exc}") from exc

    if len(raw) != frames * channels * width:
        raise ValueError("input WAV is truncated")

    target_frames = max(1, (frames * OUTPUT_RATE + rate // 2) // rate)

    try:
        np, torch, get_model, apply_model, convert_audio = _load_runtime()
        torch.set_num_threads(2)
        samples = np.frombuffer(raw, dtype="<i2").reshape(frames, channels).T.astype(np.float32) / 32768.0
        model = get_model("htdemucs").to("cpu").eval()
        mix = convert_audio(torch.from_numpy(samples), rate, model.samplerate, model.audio_channels)
        reference = mix.mean(0)
        mean, scale = reference.mean(), reference.std() + 1e-8
        normalized = ((mix - mean) / scale).unsqueeze(0)
        with torch.no_grad():
            stems = apply_model(model, normalized, device="cpu", num_workers=0)
        vocals = stems[0, model.sources.index("vocals")] * scale + mean
        mono = convert_audio(vocals, model.samplerate, OUTPUT_RATE, 1)
        isolated = np.asarray(mono.cpu().numpy(), dtype=np.float32)
        if isolated.ndim != 2 or isolated.shape[0] != 1:
            raise RuntimeError("Demucs returned audio with unexpected channel shape")
        isolated = isolated[0]
    except Exception as exc:
        raise RuntimeError(f"Demucs vocal isolation failed; caller may use original audio: {exc}") from exc

    if not np.isfinite(isolated).all():
        raise ValueError("Demucs returned non-finite audio samples")
    if isolated.size < target_frames:
        isolated = np.pad(isolated, (0, target_frames - isolated.size))
    else:
        isolated = isolated[:target_frames]
    pcm = np.rint(np.clip(isolated, -1.0, 1.0) * 32767.0).astype("<i2")

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destino.parent, prefix=f".{destino.name}.", delete=False) as out:
            temporary = Path(out.name)
        with wave.open(str(temporary), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(OUTPUT_RATE)
            wav.writeframes(pcm.tobytes())
        os.replace(temporary, destino)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()

    return destino


def _exit_on_sigterm(signum, _frame):
    raise SystemExit(128 + signum)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Isolate vocals from a PCM16 WAV.")
    parser.add_argument("input_wav", type=Path)
    parser.add_argument("output_wav", type=Path)
    args = parser.parse_args(argv)

    previous = signal.signal(signal.SIGTERM, _exit_on_sigterm)
    try:
        isolar_voz(args.input_wav, args.output_wav)
    except Exception as exc:
        print(f"Voice isolation failed ({type(exc).__name__})", file=sys.stderr)
        return 1
    finally:
        signal.signal(signal.SIGTERM, previous)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
