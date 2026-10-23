"""Large-v3 multilingual transcription with GPU and explicit CPU fallback."""

from __future__ import annotations

import json
import contextvars
import logging
import math
import os
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time
import wave
from math import gcd
from pathlib import Path
from contextlib import contextmanager

_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
_DATA_DIR = os.environ.get("FILMCRAFT_DATA_DIR")
if _DATA_DIR:
    _DATA_DIR_PATH = Path(_DATA_DIR)
    if not _DATA_DIR_PATH.is_absolute():
        raise ValueError("FILMCRAFT_DATA_DIR must be absolute")
    _MODEL_DIR = _DATA_DIR_PATH / "models"
else:
    _MODEL_DIR = _DATA_HOME / "filmcraft/models"
_LEGACY_WHISPER_CLI = Path.home() / ".local/share/filmcraft-vulkan/bin/whisper-cli"
_PACKAGED_WHISPER_CLI = Path("/usr/lib/filmcraft/whisper-cli")
WHISPER_CLI = Path(os.environ.get("FILMCRAFT_WHISPER_VULKAN") or
                   (_PACKAGED_WHISPER_CLI if _PACKAGED_WHISPER_CLI.is_file() else _LEGACY_WHISPER_CLI))
WHISPER_TINY_MODEL = _MODEL_DIR / "whisper-tiny/ggml-tiny.bin"
WHISPER_BASE_MODEL = _MODEL_DIR / "whisper-base/ggml-base.bin"
WHISPER_SMALL_MODEL = _MODEL_DIR / "whisper-small/ggml-small.bin"
WHISPER_MODEL = _MODEL_DIR / "whisper-large-v3/ggml-large-v3.bin"
WHISPER_LARGE_V3_Q5_MODEL = _MODEL_DIR / "whisper-large-v3-q5_0/ggml-large-v3-q5_0.bin"
WHISPER_TURBO_MODEL = _MODEL_DIR / "whisper-large-v3-turbo/ggml-large-v3-turbo.bin"
_LARGE_V3_Q5_MODEL_ID = "whisper-large-v3-q5_0"
_GPU_MARKER = re.compile(r"FILMCRAFT_GPU_REQUIRED:\s*Vulkan\d+\s*\|\s*AMD Radeon", re.I)
_TIMEOUT = 2 * 60 * 60
_ISOLATION_TIMEOUT = 2 * 60 * 60
_GIB = 1024 ** 3
_STATE_BYTES = 584_160_000
_SCRATCH_BYTES = 256 * 1024**2
_PREFLIGHT_RECOVERY_SECONDS = 1.0
_PREFLIGHT_POLL_SECONDS = 0.1
_MEMORY_POLL_SECONDS = 0.05
_EXPECTED_MODEL_SIZE = 3_095_033_483
_EXPECTED_TINY_MODEL_SIZE = 77_691_713
_EXPECTED_BASE_MODEL_SIZE = 147_951_465
_EXPECTED_SMALL_MODEL_SIZE = 487_601_967
_EXPECTED_LARGE_V3_Q5_MODEL_SIZE = 1_081_140_203
_EXPECTED_TURBO_MODEL_SIZE = 1_624_555_275
_MODEL_MAGIC = 0x67676D6C
_LARGE_V3_Q5_HEADER = (0x67676D6C, 51_866, 1_500, 1_280, 20, 32,
                       448, 1_280, 20, 32, 128, 2_008)
_PROGRESS_PREFIX = "FILMCRAFT_PROGRESS "
_PROGRESS_RANGE = contextvars.ContextVar("filmcraft_progress_range", default=(0.0, 1.0))
_WHISPER_EOT_TOKEN_ID = 50_257
_MAX_JSON_BYTES = 64 * 1024 * 1024
_MAX_LOG_BYTES = 16 * 1024
_LOG_HALF_BYTES = _MAX_LOG_BYTES // 2
_LOG = logging.getLogger("filmcraft.voice-worker.transcription")


class TranscriptionCancelled(BaseException):
    """Raised on SIGTERM so the active worker process can be reaped."""


class InsufficientMemoryError(RuntimeError):
    """Raised before a selected Whisper model starts without required memory headroom."""


class MemoryPressureError(RuntimeError):
    """Raised after terminating a child that crossed the memory safety guard."""


class OriginalAudioPreparationError(RuntimeError):
    """Raised when original PCM cannot be converted for ASR."""


def _handle_sigterm(_signum, _frame):
    raise TranscriptionCancelled("transcription cancelled by SIGTERM")


def _mem_available_bytes() -> int:
    match = re.search(r"^MemAvailable:\s+(\d+)\s+kB$", Path("/proc/meminfo").read_text(), re.M)
    if not match:
        raise RuntimeError("Cannot read MemAvailable from /proc/meminfo")
    return int(match.group(1)) * 1024


def _mem_total_bytes() -> int:
    match = re.search(r"^MemTotal:\s+(\d+)\s+kB$", Path("/proc/meminfo").read_text(), re.M)
    if not match:
        raise RuntimeError("Cannot read MemTotal from /proc/meminfo")
    return int(match.group(1)) * 1024


def _memory_guard_bytes(total_bytes: int) -> int:
    return total_bytes * 17 // 100


def _model_memory_budget(model_bytes: int, total_bytes: int) -> dict[str, int]:
    guard = _memory_guard_bytes(total_bytes)
    return {"model_bytes": model_bytes, "state_bytes": _STATE_BYTES,
            "scratch_bytes": _SCRATCH_BYTES, "guard_bytes": guard,
            "required_bytes": model_bytes + _STATE_BYTES + _SCRATCH_BYTES + guard}


def _whisper_model_config() -> tuple[str, Path, int, str]:
    selected = os.environ.get("FILMCRAFT_VOICE_MODEL", "whisper-large-v3")
    models = {
        "whisper-tiny": (WHISPER_TINY_MODEL, _EXPECTED_TINY_MODEL_SIZE, "tiny"),
        "whisper-base": (WHISPER_BASE_MODEL, _EXPECTED_BASE_MODEL_SIZE, "base"),
        "whisper-small": (WHISPER_SMALL_MODEL, _EXPECTED_SMALL_MODEL_SIZE, "small"),
        "whisper-large-v3": (WHISPER_MODEL, _EXPECTED_MODEL_SIZE, "large-v3"),
        _LARGE_V3_Q5_MODEL_ID: (WHISPER_LARGE_V3_Q5_MODEL, _EXPECTED_LARGE_V3_Q5_MODEL_SIZE,
                                "large-v3-q5_0"),
        "whisper-large-v3-turbo": (WHISPER_TURBO_MODEL, _EXPECTED_TURBO_MODEL_SIZE, "large-v3-turbo"),
    }
    if selected in models:
        path, size, faster_name = models[selected]
        resolved_path = os.environ.get("FILMCRAFT_VOICE_MODEL_PATH")
        if resolved_path is not None:
            path = Path(resolved_path)
            if not path.is_absolute():
                raise ValueError("FILMCRAFT_VOICE_MODEL_PATH must be absolute")
            if path.name != f"ggml-{faster_name}.bin":
                raise ValueError(f"FILMCRAFT_VOICE_MODEL_PATH does not match {selected}: {path}")
        return selected, path, size, faster_name
    raise ValueError(f"Unsupported FILMCRAFT_VOICE_MODEL: {selected}")


def _voice_language() -> str:
    selected = os.environ.get("FILMCRAFT_VOICE_LANGUAGE", "auto")
    if selected == "auto" or re.fullmatch(r"[a-z]{2,3}", selected):
        return selected
    raise ValueError(f"Unsupported FILMCRAFT_VOICE_LANGUAGE: {selected}")


def _emit_worker_progress(fraction: float, stage: str, stream=None) -> None:
    if stream is None:
        stream = sys.stderr
    start, span = _PROGRESS_RANGE.get()
    mapped_fraction = start + span * max(0.0, min(1.0, fraction))
    stream.write(_PROGRESS_PREFIX + json.dumps({"fraction": mapped_fraction,
                                                "stage": stage}, separators=(",", ":")) + "\n")
    stream.flush()


@contextmanager
def _progress_scope(start: float, span: float):
    token = _PROGRESS_RANGE.set((start, span))
    try:
        yield
    finally:
        _PROGRESS_RANGE.reset(token)


def _consume_whisper_progress(stderr, state: dict, callback) -> None:
    data = os.pread(stderr.fileno(), 8192, state["offset"])
    state["offset"] += len(data)
    state["buffer"].extend(data)
    if len(state["buffer"]) > 8192:
        del state["buffer"][:-4096]
    matches = list(re.finditer(rb"progress\s*=\s*(\d+)%", state["buffer"]))
    for match in matches:
        percent = min(100, int(match.group(1)))
        if percent > state["percent"]:
            state["percent"] = percent
            callback((0.30 + 0.65 * percent / 100.0, "asr"))
    if matches:
        del state["buffer"][:matches[-1].end()]


def _require_model_memory(backend: str, model_id: str) -> None:
    _, _, model_bytes, _ = _whisper_model_config()
    total = _mem_total_bytes()
    budget = _model_memory_budget(model_bytes, total)
    required = budget["required_bytes"]
    available = _mem_available_bytes()
    initial_available = available
    started = time.monotonic()
    deadline = started + _PREFLIGHT_RECOVERY_SECONDS
    while available < required:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(_PREFLIGHT_POLL_SECONDS, remaining))
        available = _mem_available_bytes()
    waited_ms = int((time.monotonic() - started) * 1000)
    _LOG.info("Whisper memory budget: model=%s backend=%s initial_available_bytes=%d "
              "available_bytes=%d total_bytes=%d "
              "used_percent=%.1f required_bytes=%d guard_bytes=%d wait_ms=%d", model_id,
              backend, initial_available, available, total,
              100.0 * (total - available) / total, required,
              budget["guard_bytes"], waited_ms)
    if available < required:
        raise InsufficientMemoryError(
            f"Insufficient available memory for {model_id} {backend}; available_bytes={available}, "
            f"required_bytes={required}"
        )


def _kill_and_reap(process) -> None:
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (AttributeError, OSError):
            try:
                process.kill()
            except OSError:
                pass
    process.wait()


def _run_child(command: list[str], stderr, timeout: float, *, monitor_memory: bool,
               progress_callback=None) -> int:
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=stderr, shell=False,
                               start_new_session=True)
    deadline = time.monotonic() + timeout
    progress_state = {"offset": 0, "buffer": bytearray(), "percent": -1}
    try:
        while process.poll() is None:
            if progress_callback:
                _consume_whisper_progress(stderr, progress_state, progress_callback)
            if monitor_memory:
                _check_memory_guard()
            if time.monotonic() >= deadline:
                raise RuntimeError("child process timed out")
            time.sleep(_MEMORY_POLL_SECONDS)
        if progress_callback:
            _consume_whisper_progress(stderr, progress_state, progress_callback)
        return process.wait()
    except BaseException:
        _kill_and_reap(process)
        raise


def _check_memory_guard() -> None:
    if _mem_available_bytes() < _memory_guard_bytes(_mem_total_bytes()):
        raise MemoryPressureError("MemAvailable crossed the 83% used-memory limit")


def isolar_voz(origem: Path, destino: Path) -> Path:
    origem, destino = Path(origem), Path(destino)
    command = [sys.executable, str(Path(__file__).with_name("isolation.py")),
               str(origem), str(destino)]
    with tempfile.TemporaryFile() as stderr:
        try:
            code = _run_child(command, stderr, _ISOLATION_TIMEOUT, monitor_memory=True)
        except MemoryPressureError:
            raise RuntimeError("Demucs isolation stopped by memory guard") from None
        diagnostic = _bounded_log(stderr)
    if code:
        raise RuntimeError(f"Demucs isolation failed ({code}): {diagnostic}")
    if not destino.is_file():
        raise RuntimeError("Demucs isolation produced no WAV")
    return destino


def _preparar_wav_original(origem: Path, destino: Path) -> Path:
    if __package__:
        from .isolation import MAX_INPUT_BYTES, MAX_INPUT_SECONDS
    else:
        from isolation import MAX_INPUT_BYTES, MAX_INPUT_SECONDS

    origem, destino = Path(origem), Path(destino)
    try:
        with wave.open(str(origem), "rb") as audio:
            channels, width, rate, frames = (audio.getnchannels(), audio.getsampwidth(),
                                              audio.getframerate(), audio.getnframes())
            if audio.getcomptype() != "NONE" or width != 2:
                raise ValueError("original ASR input must be uncompressed PCM16 WAV")
            if channels < 1 or rate < 1 or frames < 1:
                raise ValueError("original ASR input must contain audio")
            if frames > rate * MAX_INPUT_SECONDS or frames * channels * width > MAX_INPUT_BYTES:
                raise ValueError("original ASR input exceeds audio preparation limits")
            if channels == 1 and rate == 16_000:
                pcm = audio.readframes(frames)
                if len(pcm) != frames * width:
                    raise ValueError("original ASR WAV is truncated")
            else:
                samples = _ler_wav_f32(origem)
                import numpy as np

                pcm = np.rint(np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
        with wave.open(str(destino), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(16_000)
            audio.writeframes(pcm)
    except OriginalAudioPreparationError:
        raise
    except (ImportError, OSError, RuntimeError, ValueError, wave.Error) as error:
        raise OriginalAudioPreparationError(str(error)) from error
    return destino


def _drm_devices() -> list[tuple[str, str]]:
    devices = []
    for device in Path("/sys/class/drm").glob("card[0-9]*/device"):
        try:
            vendor = (device / "vendor").read_text().strip().lower()
            driver = (device / "driver").resolve().name.lower()
        except OSError:
            continue
        devices.append((vendor, driver))
    return devices


def _selecionar_backend() -> str:
    devices = _drm_devices()
    if any(vendor == "0x1002" and driver == "amdgpu" for vendor, driver in devices):
        return "amd"
    if any(vendor == "0x10de" and driver in {"nvidia", "nvidia_drm"} for vendor, driver in devices):
        try:
            import ctranslate2
        except ImportError as error:
            raise RuntimeError("NVIDIA GPU found, but CTranslate2 is unavailable") from error
        if ctranslate2.get_cuda_device_count() > 0:
            return "nvidia"
        raise RuntimeError("NVIDIA GPU found, but CTranslate2 reports no CUDA device")
    raise RuntimeError("No supported physical AMD or NVIDIA GPU found")


def _duracao_wav(path: Path) -> float:
    with wave.open(str(path), "rb") as audio:
        if audio.getframerate() <= 0:
            raise ValueError("WAV has invalid sample rate")
        duration = audio.getnframes() / audio.getframerate()
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("WAV has no audio frames")
    return duration


def _bounded_log(stderr) -> str:
    stderr.seek(0, 2)
    size = stderr.tell()
    stderr.seek(0)
    if size <= _MAX_LOG_BYTES:
        return stderr.read(size).decode("utf-8", "replace")
    head = stderr.read(min(_LOG_HALF_BYTES, size))
    stderr.seek(max(_LOG_HALF_BYTES, size - _LOG_HALF_BYTES))
    tail = stderr.read(_LOG_HALF_BYTES)
    return (head + b"\n...[middle of log omitted]...\n" + tail).decode("utf-8", "replace")


def _validar_modelo(path: Path, expected_size: int, model_id: str) -> None:
    q5_model = model_id == _LARGE_V3_Q5_MODEL_ID
    try:
        if path.stat().st_size != expected_size:
            raise RuntimeError(f"Whisper model size does not match selected {model_id}")
        with path.open("rb") as model:
            header = model.read(48 if q5_model else 4)
    except OSError as error:
        raise RuntimeError(f"Cannot inspect Whisper model: {error}") from error
    if q5_model:
        if len(header) != 48 or struct.unpack("<12I", header) != _LARGE_V3_Q5_HEADER:
            raise RuntimeError("Whisper GGML header does not match large-v3 Q5_0 provenance")
    elif len(header) != 4 or struct.unpack("<I", header)[0] != _MODEL_MAGIC:
        raise RuntimeError("Whisper model has invalid GGML header")


def _token_probability(row: dict) -> float | None:
    values = []
    for token in row.get("tokens", []):
        if not isinstance(token, dict):
            return None
        text = token.get("text", "")
        if not isinstance(text, str):
            return None
        try:
            token_id = int(token["id"])
        except (KeyError, TypeError, ValueError):
            token_id = None
        if (not text.strip() or text.startswith("<|") or
                (token_id is not None and token_id >= _WHISPER_EOT_TOKEN_ID)):
            continue
        try:
            probability = float(token["p"])
        except (KeyError, TypeError, ValueError):
            return None
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            return None
        values.append(probability)
    return sum(values) / len(values) if values else None


def _transcrever_amd(audio: Path, word_timestamps: bool = False, *, use_gpu: bool = True) -> dict:
    model_id, model_path, expected_size, _ = _whisper_model_config()
    language = _voice_language()
    if not WHISPER_CLI.is_file():
        raise FileNotFoundError(f"Whisper CLI is missing: {WHISPER_CLI}")
    if not model_path.is_file():
        raise FileNotFoundError(f"Whisper model {model_id} is missing: {model_path}")
    _validar_modelo(model_path, expected_size, model_id)
    backend = "amd" if use_gpu else "cpu"
    _require_model_memory(backend, model_id)
    with tempfile.TemporaryDirectory(prefix="filmcraft-whisper-") as folder:
        prefix = Path(folder) / "transcript"
        command = [str(WHISPER_CLI), "--threads", "2", "--model", str(model_path), "--file", str(audio),
                   "--language", language, "--output-json-full" if word_timestamps else "--output-json",
                   "--output-file", str(prefix), "--print-progress", "--max-context", "0"]
        if word_timestamps:
            command.extend(["-ml", "1", "-sow"])
        if not use_gpu:
            command.append("--no-gpu")
        with tempfile.TemporaryFile() as stderr:
            try:
                _emit_worker_progress(0.25, "model_loading")
                code = _run_child(command, stderr, _TIMEOUT, monitor_memory=True,
                                  progress_callback=lambda event: _emit_worker_progress(*event))
            except MemoryPressureError:
                raise
            except RuntimeError as error:
                if str(error) == "child process timed out":
                    raise RuntimeError(f"Whisper {backend} transcription timed out") from error
                raise
            diagnostic = _bounded_log(stderr)
        if code:
            raise RuntimeError(f"Whisper {backend} failed ({code}): {diagnostic}")
        if use_gpu and not _GPU_MARKER.search(diagnostic):
            raise RuntimeError(f"AMD Whisper did not confirm physical Vulkan GPU use: {diagnostic}")
        output = prefix.with_suffix(".json")
        try:
            if output.stat().st_size > _MAX_JSON_BYTES:
                raise RuntimeError("AMD Whisper JSON exceeds size limit")
            payload = json.loads(output.read_text(encoding="utf-8"))
            language = payload["result"]["language"]
            rows = payload["transcription"]
            segments = [{"start": row["offsets"]["from"] / 1000.0,
                         "end": row["offsets"]["to"] / 1000.0,
                         "text": row["text"]} for row in rows]
            words = [{**segment, **({"p": probability} if (probability := _token_probability(row)) is not None else {}),
                      "timestamp_type": "estimated"} for row, segment in zip(rows, segments)] if word_timestamps else []
        except RuntimeError:
            raise
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise RuntimeError("AMD Whisper returned invalid JSON transcription") from error
        if not isinstance(language, str) or not language:
            raise RuntimeError("AMD Whisper returned no detected language")
        return {"language": language, "backend": backend, "segments": segments, "words": words,
                "model": model_id}


def _ler_wav_f32(path: Path):
    import numpy as np

    with wave.open(str(path), "rb") as audio:
        channels, width, rate, count = (audio.getnchannels(), audio.getsampwidth(),
                                        audio.getframerate(), audio.getnframes())
        if channels < 1 or width != 2 or rate < 1 or count < 1:
            raise ValueError("NVIDIA transcription requires non-empty PCM16 WAV")
        samples = np.frombuffer(audio.readframes(count), dtype="<i2")
    if samples.size != count * channels:
        raise ValueError("WAV frame data is truncated")
    samples = samples.reshape(-1, channels).astype(np.float32).mean(axis=1) / 32768.0
    if rate != 16_000:
        try:
            from scipy.signal import resample_poly
        except ImportError as error:
            raise RuntimeError("NVIDIA WAV resampling requires scipy.signal.resample_poly") from error
        divisor = gcd(rate, 16_000)
        samples = resample_poly(samples, 16_000 // divisor, rate // divisor).astype(np.float32)
        target_count = max(1, round(count * 16_000 / rate))
        if samples.size < target_count:
            samples = np.pad(samples, (0, target_count - samples.size))
        else:
            samples = samples[:target_count]
    return samples


def _transcrever_nvidia(audio: Path, word_timestamps: bool = False) -> dict:
    model_id, _, _, faster_name = _whisper_model_config()
    if model_id == _LARGE_V3_Q5_MODEL_ID:
        raise RuntimeError("GGML Q5_0 requires whisper.cpp; CTranslate2 cannot load this model")
    import ctranslate2
    from faster_whisper import WhisperModel

    if ctranslate2.get_cuda_device_count() < 1:
        raise RuntimeError("CTranslate2 reports no CUDA device")
    language = _voice_language()
    _require_model_memory("nvidia", model_id)
    _emit_worker_progress(0.25, "model_loading")
    model = WhisperModel(faster_name, device="cuda", compute_type="float16")
    duration = _duracao_wav(audio)
    segments, info = model.transcribe(_ler_wav_f32(audio), language=None if language == "auto" else language, task="transcribe",
                                      word_timestamps=word_timestamps,
                                      condition_on_previous_text=False)
    result, words = [], []
    for segment in segments:
        _check_memory_guard()
        _emit_worker_progress(min(0.95, 0.30 + 0.65 * segment.end / duration), "asr")
        result.append({"start": segment.start, "end": segment.end, "text": segment.text})
        if word_timestamps:
            words.extend({"start": word.start, "end": word.end, "text": word.word,
                          **({"p": word.probability}
                             if getattr(word, "probability", None) is not None else {}),
                          "timestamp_type": "estimated"}
                         for word in (segment.words or []))
    return {"language": info.language, "backend": "nvidia", "segments": result, "words": words,
            "model": model_id}


def _validar_segments(segments, duration: float) -> list[dict]:
    result = []
    for index, segment in enumerate(segments):
        try:
            start, end = float(segment["start"]), float(segment["end"])
            text = segment["text"]
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"segment {index} is missing valid fields") from error
        if not isinstance(text, str):
            raise ValueError(f"segment {index} has invalid text")
        if not math.isfinite(start) or not math.isfinite(end) or end < start:
            raise ValueError(f"segment {index} has invalid timestamp")
        text = text.strip()
        if not text:
            continue
        result.append({"start": max(0.0, min(duration, start)),
                       "end": max(0.0, min(duration, end)), "text": text})
    return result


def _validar_words(words, duration: float) -> list[dict]:
    result = []
    for word in words:
        validated = _validar_segments([word], duration)
        if not validated:
            continue
        item = validated[0]
        if "p" in word:
            probability = float(word["p"])
            if not math.isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError("word has invalid probability")
            item["p"] = probability
        if "timestamp_type" in word:
            if word["timestamp_type"] != "estimated":
                raise ValueError("word has invalid timestamp type")
            item["timestamp_type"] = "estimated"
        result.append(item)
    return result


def _transcrever_audio(origem: Path, word_timestamps: bool) -> dict:
    origem = Path(origem)
    _voice_language()
    duration = _duracao_wav(origem)
    fallback_reason = None
    model_id, _, _, _ = _whisper_model_config()
    if model_id == _LARGE_V3_Q5_MODEL_ID:
        devices = _drm_devices()
        backend = "amd" if any(vendor == "0x1002" and driver == "amdgpu" for vendor, driver in devices) else "cpu"
        if backend == "cpu" and any(vendor == "0x10de" and driver in {"nvidia", "nvidia_drm"}
                                      for vendor, driver in devices):
            fallback_reason = "q5_0_requires_whisper_cpp"
            _LOG.warning("GGML Q5_0 is unsupported by CTranslate2 CUDA; using whisper.cpp CPU")
    else:
        try:
            backend = _selecionar_backend()
        except Exception:
            backend, fallback_reason = "cpu", "gpu_unavailable"
            _LOG.warning("No supported GPU backend; using CPU with selected Whisper model")
    # Keep isolation, ASR, lazy segment consumption, and cleanup in one scope.
    with tempfile.TemporaryDirectory(prefix="filmcraft-voice-") as folder:
        isolado, original_16k = Path(folder) / "isolated.wav", Path(folder) / "original-16k.wav"
        isolation_available = False
        isolation_requested = os.environ.get("FILMCRAFT_VOICE_ISOLATION", "original") == "demucs"
        _emit_worker_progress(0.02, "preparing_audio")
        if isolation_requested:
            try:
                _LOG.info("Isolating voice into temporary WAV")
                isolado = Path(isolar_voz(origem, isolado))
                isolation_available = True
                _LOG.info("Voice isolation completed; preparing original WAV for Whisper")
            except Exception as error:
                _LOG.warning("Voice isolation failed; preparing original WAV: %s", error)
        asr_input, asr_input_fallback_reason = "original", None
        if isolation_requested and isolation_available:
            audio, asr_input = isolado, "isolated"
        else:
            try:
                audio = _preparar_wav_original(origem, original_16k)
            except OriginalAudioPreparationError:
                if not isolation_available:
                    raise
                audio, asr_input = isolado, "isolated"
                asr_input_fallback_reason = "original_decode_failed"
                _LOG.warning("Original audio preparation failed; using isolated WAV for Whisper")
        try:
            # The TemporaryDirectory removes isolated audio on every exit path.
            if backend == "amd":
                try:
                    with _progress_scope(0.0, 0.80):
                        result = _transcrever_amd(audio, word_timestamps, use_gpu=True)
                except Exception as error:
                    fallback_reason = ("gpu_memory_guard" if isinstance(error, MemoryPressureError)
                                       else "gpu_memory_preflight" if isinstance(error, InsufficientMemoryError)
                                       else "gpu_transcription_failed")
                    _LOG.warning("AMD Whisper failed (%s); retrying same model on CPU",
                                 fallback_reason)
                    _emit_worker_progress(0.82, "cpu_fallback")
                    with _progress_scope(0.82, 0.18):
                        result = _transcrever_amd(audio, word_timestamps, use_gpu=False)
            elif backend == "nvidia":
                try:
                    with _progress_scope(0.0, 0.80):
                        result = _transcrever_nvidia(audio, word_timestamps)
                except Exception as error:
                    fallback_reason = ("gpu_memory_guard" if isinstance(error, MemoryPressureError)
                                       else "gpu_memory_preflight" if isinstance(error, InsufficientMemoryError)
                                       else "gpu_transcription_failed")
                    _LOG.warning("NVIDIA Whisper failed; retrying same model on CPU")
                    _emit_worker_progress(0.82, "cpu_fallback")
                    with _progress_scope(0.82, 0.18):
                        result = _transcrever_amd(audio, word_timestamps, use_gpu=False)
            else:
                result = _transcrever_amd(audio, word_timestamps, use_gpu=False)
            if not isinstance(result["language"], str) or not result["language"]:
                raise ValueError("transcriber returned no detected language")
            result["segments"] = _validar_segments(result["segments"], duration)
            result["words"] = _validar_words(result["words"], duration)
            model_id, _, _, _ = _whisper_model_config()
            output = {"language": result["language"], "backend": result.get("backend", backend),
                      "model": result.get("model", model_id),
                      "segments": result["segments"], "words": result["words"],
                      "isolated": asr_input == "isolated", "isolation_available": isolation_available,
                      "asr_input": asr_input}
            if asr_input_fallback_reason:
                output["asr_input_fallback_reason"] = asr_input_fallback_reason
            if fallback_reason:
                output["fallback_reason"] = fallback_reason
            return output
        finally:
            _LOG.info("Cleaning temporary transcription audio")


def transcrever_audio(origem: Path) -> list[dict]:
    """Transcribe speech; return only segment start/end/text fields."""
    return _transcrever_audio(origem, word_timestamps=False)["segments"]


def transcrever_audio_detalhado(origem: Path) -> dict:
    """Return detected language, backend, segments, and word-timed segments."""
    return _transcrever_audio(origem, word_timestamps=True)


def _write_json_atomic(path: Path, value: dict) -> None:
    path = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as out:
            temporary = Path(out.name)
            json.dump(value, out, ensure_ascii=False, allow_nan=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Transcribe WAV with physical AMD/NVIDIA GPU")
    parser.add_argument("input_wav", type=Path)
    parser.add_argument("output_json", type=Path)
    args = parser.parse_args(argv)
    if args.input_wav.resolve() == args.output_json.resolve():
        parser.error("input WAV and output JSON must be different files")
    previous_handler = signal.signal(signal.SIGTERM, _handle_sigterm)
    previous_level, previous_propagate = _LOG.level, _LOG.propagate
    log_handler = logging.StreamHandler(sys.stderr)
    log_handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    _LOG.addHandler(log_handler)
    _LOG.setLevel(logging.INFO)
    _LOG.propagate = False
    try:
        _LOG.info("Starting transcription for %s", args.input_wav)
        result = transcrever_audio_detalhado(args.input_wav)
        _write_json_atomic(args.output_json, result)
        _LOG.info("Wrote transcription JSON to %s", args.output_json)
        return 0
    except TranscriptionCancelled as error:
        _LOG.info("%s", error)
        return 130
    except Exception as error:
        _LOG.error("Transcription failed: %s", error)
        return 1
    finally:
        _LOG.removeHandler(log_handler)
        log_handler.close()
        _LOG.setLevel(previous_level)
        _LOG.propagate = previous_propagate
        signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    raise SystemExit(main())
