# Voice worker transcription

`transcrever_audio(origem)` keeps its simple list of `{start, end, text}` segments. The detailed API
returns language, actual backend, selected model, source/isolation metadata, segments, and word-timed
words. Whisper token probability is exposed as `p` only when supplied by the decoder; word timestamps
are labeled `estimated`. No transcript text is filtered, deduplicated, or rewritten.

FilmCraft passes the selected model ID and its absolute model-file path from the application data
directory. A standalone worker uses `<FILMCRAFT_DATA_DIR>/models` when set, else
`$XDG_DATA_HOME/filmcraft/models` or `~/.local/share/filmcraft/models`. Supported IDs are
`whisper-tiny`, `whisper-base`, `whisper-small`, `whisper-large-v3`, and
`whisper-large-v3-q5_0` and `whisper-large-v3-turbo`; paths must use the GGML filename for the selected
ID. This worker never downloads weights. `whisper-large-v3-q5_0` is the 32-layer Large-v3 architecture
with Q5_0 GGML weights, pinned by the model catalogue to the `ggerganov/whisper.cpp` revision and
SHA-256. The worker checks its exact size and complete GGML header, including the Large-v3 dimensions
and Q5_0 type, before launch. It uses the installed whisper.cpp CLI on AMD Vulkan and CPU; it does not
pass GGML weights to faster-whisper/CTranslate2. On NVIDIA-only systems it uses whisper.cpp CPU and
records `q5_0_requires_whisper_cpp`. Other supported models retain the existing AMD-whisper.cpp and
NVIDIA-faster-whisper routes. `FILMCRAFT_VOICE_LANGUAGE` accepts lowercase two- or three-letter ISO
language codes or
`auto`; FilmCraft sends `auto` when language detection is selected. NVIDIA passes `language=None` for
`auto`, and `condition_on_previous_text=False` avoids carrying musical text between windows. The
result's `model` field records the selected model ID, and `language` remains the detected language.

Audio prepared from the original PCM is the default ASR input. The measured original source produced
a more accurate music transcript than Demucs on the tested clip. Set `FILMCRAFT_VOICE_ISOLATION=demucs`
to explicitly run the isolated path; successful isolation becomes the ASR input, and the original is
used if Demucs fails. Original input preparation remains the fallback when isolation is not requested.
Demucs, when requested, runs in a separate subprocess. Temporary audio is removed after success,
failure, timeout, or cancellation.

Before launching Whisper, the worker checks `MemAvailable` against the selected checkpoint size,
584,160,000 bytes of logged state buffers, 256 MiB of scratch space, and a guard equal to 17% of
physical `MemTotal`. This limits total RAM use to 83%, leaving a 2 percentage-point margin below the
85% ceiling. Q5_0 retains Large-v3's 32-layer state budget. The state estimate remains fixed for Turbo
because its encoder depth is still 32 layers; proportional scaling has not been validated. A short
recovery wait is allowed before the preflight rejects insufficient memory. While the child runs, the
same guard is polled; crossing it terminates and reaps the process group. GPU failure retries the same
model on CPU with
`--no-gpu` and two threads. If the CPU preflight also fails, transcription returns a handled error.
Result metadata reports `backend: "cpu"` and a fallback reason when applicable.

Worker progress is emitted on stderr as `FILMCRAFT_PROGRESS {"fraction":0.0,"stage":"..."}` JSON
lines. These contain only stage/fraction metadata, never transcript text. AMD's CLI progress and
NVIDIA segment timestamps advance the ASR fraction. Detailed AMD output uses full JSON, one token per
word, and token probabilities; DTW alignment is not enabled. Logs and JSON output remain bounded.
The pinned whisper.cpp `no_context` setting only clears the initial prompt; AMD and CPU invocations
also pass `--max-context 0` to prevent prompt text from being recycled between audio windows.
Progress stays monotonic across GPU fallback: GPU attempt progress maps to 0–0.80, CPU retry starts
at 0.82 and maps its progress through 1.0. Only the final worker completion should report 1.0.

Install NVIDIA-only packages from `requirements-transcription-nvidia.txt` only in the NVIDIA
environment. Run the mocked tests with:

```sh
python3 -m unittest discover -s voice-worker -p 'test_*.py'
```

The tests validate process cleanup, memory gating, fallback, model selection, progress, metadata, and
decoder arguments. They do not prove hardware execution.
