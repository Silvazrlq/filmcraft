import builtins
import hashlib
import io
import math
import json
import os
import runpy
import subprocess
import struct
import tempfile
import types
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import transcription


def wav(path: Path, seconds: int = 2) -> Path:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\0\0" * 16000 * seconds)
    return path


def fake_model(path: Path) -> Path:
    path.write_bytes(transcription._MODEL_MAGIC.to_bytes(4, "little"))
    return path


def fake_large_v3_q5_model(path: Path, header=None) -> Path:
    path.write_bytes(struct.pack("<12I", *(header or transcription._LARGE_V3_Q5_HEADER)))
    return path


class TranscriptionTests(unittest.TestCase):
    def test_paths_use_packaged_overrides_and_xdg_model_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable = root / "custom-whisper-cli"
            data_home = root / "data"
            with patch.dict(os.environ, {
                "FILMCRAFT_WHISPER_VULKAN": str(executable),
                "XDG_DATA_HOME": str(data_home),
                "HOME": str(root / "home"),
            }, clear=True):
                module = runpy.run_path(str(Path(__file__).with_name("transcription.py")))

        self.assertEqual(module["WHISPER_CLI"], executable)
        self.assertEqual(module["WHISPER_MODEL"], data_home / "filmcraft/models/whisper-large-v3/ggml-large-v3.bin")
        self.assertEqual(module["WHISPER_TURBO_MODEL"], data_home / "filmcraft/models/whisper-large-v3-turbo/ggml-large-v3-turbo.bin")
        self.assertEqual(module["WHISPER_LARGE_V3_Q5_MODEL"],
                         data_home / "filmcraft/models/whisper-large-v3-q5_0/ggml-large-v3-q5_0.bin")

    def test_paths_fall_back_to_legacy_cli_and_home_model_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "home"
            with patch.dict(os.environ, {"HOME": str(home)}, clear=True), \
                 patch.object(Path, "is_file", return_value=False):
                module = runpy.run_path(str(Path(__file__).with_name("transcription.py")))

        self.assertEqual(module["WHISPER_CLI"], home / ".local/share/filmcraft-vulkan/bin/whisper-cli")
        self.assertEqual(module["WHISPER_MODEL"], home / ".local/share/filmcraft/models/whisper-large-v3/ggml-large-v3.bin")

    def test_paths_use_data_dir_models_before_xdg(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data_dir, data_home = root / "filmcraft-data", root / "xdg-data"
            with patch.dict(os.environ, {
                "FILMCRAFT_DATA_DIR": str(data_dir),
                "XDG_DATA_HOME": str(data_home),
                "HOME": str(root / "home"),
            }, clear=True):
                module = runpy.run_path(str(Path(__file__).with_name("transcription.py")))
        self.assertEqual(module["_MODEL_DIR"], data_dir / "models")

    def test_model_selection_defaults_to_compatible_large_v3(self):
        model_config = getattr(transcription, "_whisper_model_config", None)
        self.assertTrue(callable(model_config))
        with patch.dict("os.environ", {}, clear=True):
            model_id, path, size, faster_name = model_config()
        self.assertEqual((model_id, path, size, faster_name),
                         ("whisper-large-v3", transcription.WHISPER_MODEL,
                          transcription._EXPECTED_MODEL_SIZE, "large-v3"))

    def test_model_selection_accepts_turbo_without_download(self):
        model_config = getattr(transcription, "_whisper_model_config", None)
        self.assertTrue(callable(model_config))
        with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-large-v3-turbo"}):
            model_id, path, size, faster_name = model_config()
        self.assertEqual((model_id, path, size, faster_name),
                         ("whisper-large-v3-turbo", transcription.WHISPER_TURBO_MODEL,
                          1_624_555_275, "large-v3-turbo"))

    def test_model_selection_accepts_large_v3_q5_0_without_download(self):
        with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-large-v3-q5_0"}):
            model_id, path, size, cli_name = transcription._whisper_model_config()
        self.assertEqual((model_id, path, size, cli_name),
                         ("whisper-large-v3-q5_0", transcription.WHISPER_LARGE_V3_Q5_MODEL,
                          1_081_140_203, "large-v3-q5_0"))

    def test_model_selection_matches_linux_vulkan_catalogue(self):
        model_config = getattr(transcription, "_whisper_model_config", None)
        self.assertTrue(callable(model_config))
        models = [
            ("whisper-tiny", 77_691_713, "tiny"),
            ("whisper-base", 147_951_465, "base"),
            ("whisper-small", 487_601_967, "small"),
            ("whisper-large-v3", 3_095_033_483, "large-v3"),
            ("whisper-large-v3-q5_0", 1_081_140_203, "large-v3-q5_0"),
            ("whisper-large-v3-turbo", 1_624_555_275, "large-v3-turbo"),
        ]
        for model_id, size, faster_name in models:
            with self.subTest(model=model_id), patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": model_id}):
                _, path, actual_size, actual_faster_name = model_config()
                self.assertEqual(path, transcription._MODEL_DIR / model_id / f"ggml-{faster_name}.bin")
                self.assertEqual((actual_size, actual_faster_name), (size, faster_name))
        with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-large-v3;touch /tmp/x"}):
            with self.assertRaisesRegex(ValueError, "Unsupported FILMCRAFT_VOICE_MODEL"):
                model_config()

    def test_model_selection_prefers_rust_resolved_absolute_model_path(self):
        model_config = getattr(transcription, "_whisper_model_config", None)
        self.assertTrue(callable(model_config))
        model_path = Path("/tmp/portable-data/models/whisper-base/ggml-base.bin")
        with patch.dict("os.environ", {
            "FILMCRAFT_VOICE_MODEL": "whisper-base",
            "FILMCRAFT_VOICE_MODEL_PATH": str(model_path),
        }):
            model_id, path, size, faster_name = model_config()
        self.assertEqual((model_id, path, size, faster_name),
                         ("whisper-base", model_path, 147_951_465, "base"))

    def test_model_selection_allows_custom_root_with_spaces_and_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "portable model cache"
            model_dir = root / "whisper-base"
            model_dir.mkdir(parents=True)
            source = root / "shared" / "ggml-base.bin"
            source.parent.mkdir()
            source.write_bytes(b"model fixture")
            link = model_dir / "ggml-base.bin"
            link.symlink_to(source)
            with patch.dict("os.environ", {
                "FILMCRAFT_VOICE_MODEL": "whisper-base",
                "FILMCRAFT_VOICE_MODEL_PATH": str(link),
            }):
                _, path, _, _ = transcription._whisper_model_config()
        self.assertEqual(path, link)

    def test_model_selection_rejects_relative_rust_resolved_path(self):
        with patch.dict("os.environ", {
            "FILMCRAFT_VOICE_MODEL": "whisper-base",
            "FILMCRAFT_VOICE_MODEL_PATH": "../models/ggml-base.bin",
        }):
            with self.assertRaisesRegex(ValueError, "FILMCRAFT_VOICE_MODEL_PATH must be absolute"):
                transcription._whisper_model_config()

    def test_model_selection_rejects_resolved_path_from_another_model(self):
        with patch.dict("os.environ", {
            "FILMCRAFT_VOICE_MODEL": "whisper-base",
            "FILMCRAFT_VOICE_MODEL_PATH": "/tmp/models/whisper-large-v3/ggml-large-v3.bin",
        }):
            with self.assertRaisesRegex(ValueError, "does not match whisper-base"):
                transcription._whisper_model_config()

    def test_q5_model_rejects_wrong_resolved_basename(self):
        with patch.dict("os.environ", {
            "FILMCRAFT_VOICE_MODEL": "whisper-large-v3-q5_0",
            "FILMCRAFT_VOICE_MODEL_PATH": "/tmp/models/whisper-large-v3/ggml-large-v3.bin",
        }):
            with self.assertRaisesRegex(ValueError, "does not match whisper-large-v3-q5_0"):
                transcription._whisper_model_config()

    def test_q5_model_header_proves_large_v3_architecture_and_quantization(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "ggml-large-v3-q5_0.bin"
            fake_large_v3_q5_model(model)
            transcription._validar_modelo(model, model.stat().st_size, "whisper-large-v3-q5_0")
            header = struct.unpack("<12I", model.read_bytes())
            self.assertEqual(header[9:11], (32, 128))
            self.assertEqual(header[11], 2_008)

    def test_q5_model_rejects_wrong_size_and_header_provenance(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "ggml-large-v3-q5_0.bin"
            fake_large_v3_q5_model(model)
            with self.assertRaisesRegex(RuntimeError, "size does not match selected"):
                transcription._validar_modelo(model, model.stat().st_size + 1, "whisper-large-v3-q5_0")
            fake_large_v3_q5_model(model, (*transcription._LARGE_V3_Q5_HEADER[:-1], 2_007))
            with self.assertRaisesRegex(RuntimeError, "does not match large-v3 Q5_0 provenance"):
                transcription._validar_modelo(model, model.stat().st_size, "whisper-large-v3-q5_0")

    def test_q5_model_rejects_truncated_header(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "ggml-large-v3-q5_0.bin"
            model.write_bytes(b"\x6c\x67\x67\x67" + bytes(8))
            with self.assertRaisesRegex(RuntimeError, "does not match large-v3 Q5_0 provenance"):
                transcription._validar_modelo(model, model.stat().st_size, "whisper-large-v3-q5_0")

    def test_worker_language_selection_preserves_codes_auto_and_rejects_unknown(self):
        language = getattr(transcription, "_voice_language", None)
        self.assertTrue(callable(language))
        for code in ("pt", "de", "es", "uk", "auto"):
            with self.subTest(language=code), patch.dict("os.environ", {"FILMCRAFT_VOICE_LANGUAGE": code}):
                self.assertEqual(language(), code)
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(language(), "auto")
        for invalid in ("--language", "pt;touch /tmp/x", "uk/../../tmp"):
            with self.subTest(invalid=invalid), patch.dict("os.environ", {"FILMCRAFT_VOICE_LANGUAGE": invalid}):
                with self.assertRaisesRegex(ValueError, "Unsupported FILMCRAFT_VOICE_LANGUAGE"):
                    language()

    def test_invalid_worker_language_is_rejected_before_backend_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "input.wav")
            with patch.dict("os.environ", {"FILMCRAFT_VOICE_LANGUAGE": "--language"}), \
                 patch.object(transcription, "_selecionar_backend", side_effect=AssertionError("backend started")):
                with self.assertRaisesRegex(ValueError, "Unsupported FILMCRAFT_VOICE_LANGUAGE"):
                    transcription.transcrever_audio_detalhado(source)

    def test_amd_command_uses_requested_language_and_auto(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model, audio = root / "whisper-cli", root / "ggml-base.bin", wav(root / "input.wav")
            executable.touch()
            fake_model(model)
            captured = []

            def run(command, **kwargs):
                captured.append(command)
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({
                    "result": {"language": "en"}, "transcription": []
                }))
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, wait=lambda: 0,
                                             kill=lambda: None, communicate=lambda timeout: None)

            for language in ("pt", "de", "es", "auto"):
                with self.subTest(language=language), \
                     patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-base",
                                                "FILMCRAFT_VOICE_LANGUAGE": language}), \
                     patch.object(transcription, "WHISPER_CLI", executable), \
                     patch.object(transcription, "WHISPER_BASE_MODEL", model), \
                     patch.object(transcription, "_EXPECTED_BASE_MODEL_SIZE", 4), \
                     patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                     patch.object(transcription, "_mem_available_bytes", return_value=16 * 1024**3), \
                     patch.object(transcription.subprocess, "Popen", side_effect=run):
                    transcription._transcrever_amd(audio, use_gpu=False)
                command = captured[-1]
                self.assertEqual(command[command.index("--language") + 1], language)

    def test_model_ram_budget_scales_with_f16_checkpoint_and_total_memory(self):
        budget_for_model = getattr(transcription, "_model_memory_budget", None)
        self.assertTrue(callable(budget_for_model))
        total = 16 * 1024**3
        large = budget_for_model(transcription._EXPECTED_MODEL_SIZE, total)
        turbo = budget_for_model(1_624_555_275, total)
        self.assertEqual(large["guard_bytes"], total * 17 // 100)
        self.assertEqual(large["state_bytes"], transcription._STATE_BYTES)
        self.assertEqual(large["required_bytes"], large["model_bytes"] + large["state_bytes"] +
                         large["scratch_bytes"] + large["guard_bytes"])
        self.assertLess(turbo["required_bytes"], large["required_bytes"])

    def test_turbo_amd_command_selects_turbo_f16_model_and_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model, audio = root / "whisper-cli", root / "turbo.bin", wav(root / "input.wav")
            executable.touch()
            fake_model(model)
            captured = {}

            def run(command, **kwargs):
                captured["command"] = command
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({
                    "result": {"language": "en"}, "transcription": []
                }))
                kwargs["stderr"].write(b"FILMCRAFT_GPU_REQUIRED: Vulkan0|AMD Radeon Graphics\n")
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, wait=lambda: 0,
                                             kill=lambda: None)

            with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-large-v3-turbo"}), \
                 patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_TURBO_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_TURBO_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "_mem_available_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                result = transcription._transcrever_amd(audio)

            self.assertEqual(result["model"], "whisper-large-v3-turbo")
            self.assertEqual(captured["command"][captured["command"].index("--model") + 1], str(model))

    def test_large_v3_q5_0_command_uses_whisper_cpp_model_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "ggml-large-v3-q5_0.bin"
            audio = wav(root / "input.wav")
            executable.touch()
            fake_large_v3_q5_model(model)
            captured = {}

            def run(command, **kwargs):
                captured["command"] = command
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({
                    "result": {"language": "pt"}, "transcription": []
                }))
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, wait=lambda: 0,
                                             kill=lambda: None, communicate=lambda timeout: None)

            with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-large-v3-q5_0"}), \
                 patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_LARGE_V3_Q5_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_LARGE_V3_Q5_MODEL_SIZE", model.stat().st_size), \
                 patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "_mem_available_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                result = transcription._transcrever_amd(audio, use_gpu=False)

            command = captured["command"]
            self.assertEqual(result["model"], "whisper-large-v3-q5_0")
            self.assertEqual(command[command.index("--model") + 1], str(model))
            self.assertEqual(command[command.index("--language") + 1], "auto")
            self.assertIn("--no-gpu", command)

    def test_q5_0_on_nvidia_uses_whisper_cpp_cpu_not_c_translate2(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "input.wav")
            cpu_result = {"language": "pt", "backend": "cpu", "model": "whisper-large-v3-q5_0",
                          "segments": [], "words": []}
            with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-large-v3-q5_0"}), \
                 patch.object(transcription, "_drm_devices", return_value=[("0x10de", "nvidia")]), \
                 patch.object(transcription, "_selecionar_backend", side_effect=AssertionError("CT2 backend selected")), \
                 patch.object(transcription, "_transcrever_nvidia", side_effect=AssertionError("CT2 called")), \
                 patch.object(transcription, "_transcrever_amd", return_value=cpu_result) as whisper:
                result = transcription.transcrever_audio_detalhado(source)

            whisper.assert_called_once()
            self.assertFalse(whisper.call_args.kwargs["use_gpu"])
            self.assertEqual(result["model"], "whisper-large-v3-q5_0")
            self.assertEqual(result["backend"], "cpu")
            self.assertEqual(result["fallback_reason"], "q5_0_requires_whisper_cpp")

    def test_missing_cli_and_selected_model_errors_name_the_release_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cli, model = root / "whisper-cli", root / "ggml-base.bin"
            with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-base"}), \
                 patch.object(transcription, "WHISPER_CLI", cli), \
                 patch.object(transcription, "WHISPER_BASE_MODEL", model):
                with self.assertRaisesRegex(FileNotFoundError, str(cli)):
                    transcription._transcrever_amd(root / "input.wav")

                cli.touch()
                with self.assertRaisesRegex(FileNotFoundError, str(model)):
                    transcription._transcrever_amd(root / "input.wav")

    def test_worker_progress_lines_use_json_protocol(self):
        output = io.StringIO()
        transcription._emit_worker_progress(0.25, "model_loading", output)
        self.assertEqual(json.loads(output.getvalue().removeprefix("FILMCRAFT_PROGRESS ")), {
            "fraction": 0.25, "stage": "model_loading"
        })

    def test_whisper_stderr_progress_maps_only_new_percentages(self):
        events = []
        with tempfile.TemporaryFile() as stderr:
            stderr.write(b"main: processing audio\\nwhisper_print_progress_callback: progress =   5%\\n"
                         b"whisper_print_progress_callback: progress =   5%\\n"
                         b"whisper_print_progress_callback: progress = 100%\\n")
            stderr.flush()
            state = {"offset": 0, "buffer": bytearray(), "started": False, "percent": -1}
            transcription._consume_whisper_progress(stderr, state, events.append)
        self.assertEqual(events, [(0.3325, "asr"), (0.95, "asr")])

    def test_memory_preflight_reports_available_and_model_budget(self):
        budget_for_model = getattr(transcription, "_model_memory_budget", None)
        require_memory = getattr(transcription, "_require_model_memory", None)
        self.assertTrue(callable(budget_for_model))
        self.assertTrue(callable(require_memory))
        total = 16 * 1024**3
        budget = budget_for_model(transcription._EXPECTED_MODEL_SIZE, total)
        available = budget["required_bytes"] - 1
        with patch.object(transcription, "_PREFLIGHT_RECOVERY_SECONDS", 0), \
             patch.object(transcription, "_mem_total_bytes", return_value=total), \
             patch.object(transcription, "_mem_available_bytes", return_value=available), \
             self.assertLogs(transcription._LOG.name, level="INFO") as logs:
            with self.assertRaisesRegex(transcription.InsufficientMemoryError,
                                        f"available_bytes={available}"):
                require_memory("cpu", "whisper-large-v3")
        self.assertIn("guard_bytes=", "\n".join(logs.output))

    def test_base_memory_preflight_uses_base_checkpoint_size(self):
        total = 16 * 1024**3
        required = transcription._model_memory_budget(147_951_465, total)["required_bytes"]
        with patch.dict("os.environ", {"FILMCRAFT_VOICE_MODEL": "whisper-base"}), \
             patch.object(transcription, "_mem_total_bytes", return_value=total), \
             patch.object(transcription, "_mem_available_bytes", return_value=required), \
             self.assertLogs(transcription._LOG.name, level="INFO") as logs:
            transcription._require_model_memory("amd", "whisper-base")
        self.assertIn(f"required_bytes={required}", "\n".join(logs.output))

    def test_memory_preflight_waits_briefly_for_recovery(self):
        budget_for_model = getattr(transcription, "_model_memory_budget", None)
        require_memory = getattr(transcription, "_require_model_memory", None)
        self.assertTrue(callable(budget_for_model))
        self.assertTrue(callable(require_memory))
        total = 16 * 1024**3
        required = budget_for_model(transcription._EXPECTED_MODEL_SIZE, total)["required_bytes"]
        with patch.object(transcription, "_mem_total_bytes", return_value=total), \
             patch.object(transcription, "_mem_available_bytes", side_effect=[required - 100, required - 50, required]), \
             patch.object(transcription.time, "sleep") as sleep, \
             self.assertLogs(transcription._LOG.name, level="INFO") as logs:
            require_memory("cpu", "whisper-large-v3")
        self.assertEqual(sleep.call_count, 2)
        self.assertTrue(all(call.args[0] <= 0.1 for call in sleep.call_args_list))
        self.assertIn(f"initial_available_bytes={required - 100}", "\n".join(logs.output))

    def test_gpu_memory_failure_retries_same_large_v3_on_cpu_with_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "input.wav")
            cpu_result = {"language": "en", "backend": "cpu", "segments": [], "words": []}
            with patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=RuntimeError("no separator")), \
                 patch.object(transcription, "_transcrever_amd", side_effect=[
                     transcription.MemoryPressureError("guard"), cpu_result
                 ]) as whisper:
                with self.assertLogs(transcription._LOG.name, level="WARNING"):
                    result = transcription.transcrever_audio_detalhado(source)

            self.assertEqual([call.kwargs["use_gpu"] for call in whisper.call_args_list], [True, False])
            self.assertEqual(result["backend"], "cpu")
            self.assertEqual(result["fallback_reason"], "gpu_memory_guard")

    def test_gpu_to_cpu_fallback_progress_never_moves_backwards(self):
        for backend in ("amd", "nvidia"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as folder:
                source = wav(Path(folder) / "input.wav")
                result_cpu = {"language": "en", "backend": "cpu", "segments": [], "words": []}
                attempts = []

                def gpu_attempt(*args, **kwargs):
                    attempts.append("gpu")
                    transcription._emit_worker_progress(0.95, "asr")
                    raise RuntimeError("simulated GPU failure")

                def cpu_attempt(*args, **kwargs):
                    attempts.append("cpu")
                    transcription._emit_worker_progress(0.25, "model_loading")
                    transcription._emit_worker_progress(0.95, "asr")
                    return result_cpu

                def amd_attempt(*args, **kwargs):
                    return cpu_attempt() if kwargs.get("use_gpu") is False else gpu_attempt()

                with patch.object(transcription, "_selecionar_backend", return_value=backend), \
                     patch.object(transcription, "_transcrever_amd", side_effect=amd_attempt), \
                     patch.object(transcription, "_transcrever_nvidia", side_effect=gpu_attempt), \
                     redirect_stderr(io.StringIO()) as captured:
                    result = transcription.transcrever_audio_detalhado(source)

                progress = [json.loads(line.removeprefix("FILMCRAFT_PROGRESS "))
                            for line in captured.getvalue().splitlines()
                            if line.startswith("FILMCRAFT_PROGRESS ")]
                fractions = [event["fraction"] for event in progress]
                self.assertEqual(attempts, ["gpu", "cpu"])
                self.assertTrue(all(left <= right for left, right in zip(fractions, fractions[1:])))
                self.assertEqual(progress[-3]["stage"], "cpu_fallback")
                self.assertGreaterEqual(progress[-2]["fraction"], progress[-3]["fraction"])
                self.assertEqual(result["backend"], "cpu")

    def test_cpu_fallback_aborts_before_launch_when_memory_is_still_low(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = wav(root / "input.wav")
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            fake_model(model)
            mem_total = 16 * 1024**3
            low_memory = transcription._model_memory_budget(
                4, mem_total)["required_bytes"] - 1
            with patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=RuntimeError("no separator")), \
                 patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_total_bytes", return_value=mem_total), \
                 patch.object(transcription, "_PREFLIGHT_RECOVERY_SECONDS", 0), \
                 patch.object(transcription, "_mem_available_bytes", return_value=low_memory), \
                 patch.object(transcription.subprocess, "Popen") as popen:
                with self.assertLogs(transcription._LOG.name, level="WARNING"):
                    with self.assertRaises(transcription.InsufficientMemoryError):
                        transcription.transcrever_audio_detalhado(source)

            popen.assert_not_called()

    def test_isolation_sigterm_kills_and_reaps_child(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, destination = wav(root / "source.wav"), root / "isolated.wav"
            calls = []

            class Child:
                pid = 1234
                returncode = None

                def poll(self):
                    return self.returncode

                def wait(self, timeout=None):
                    calls.append("wait")
                    self.returncode = -9
                    return self.returncode

            with patch.object(transcription.subprocess, "Popen", return_value=Child()), \
                 patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "_mem_available_bytes", side_effect=transcription.TranscriptionCancelled()), \
                 patch.object(transcription.os, "killpg", side_effect=lambda *_: calls.append("kill")):
                with self.assertRaises(transcription.TranscriptionCancelled):
                    transcription.isolar_voz(source, destination)

            self.assertEqual(calls, ["kill", "wait"])

    def test_whisper_memory_guard_kills_child(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            fake_model(model)
            calls = []

            class Child:
                pid = 4321

                def poll(self):
                    return None

                def wait(self):
                    calls.append("wait")
                    return -9

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "_mem_available_bytes", side_effect=[
                     16 * 1024**3, transcription._memory_guard_bytes(16 * 1024**3) - 1
                 ]), \
                 patch.object(transcription.subprocess, "Popen", return_value=Child()), \
                 patch.object(transcription.os, "killpg", side_effect=lambda *_: calls.append("kill")):
                with self.assertRaises(transcription.MemoryPressureError):
                    transcription._transcrever_amd(root / "input.wav")

            self.assertEqual(calls, ["kill", "wait"])

    def test_whisper_guard_polls_child_without_long_blocking_wait(self):
        class Child:
            def __init__(self):
                self.polls = 0

            def poll(self):
                self.polls += 1
                return None if self.polls < 3 else 0

            def wait(self):
                return 0

        child = Child()
        with patch.object(transcription.subprocess, "Popen", return_value=child), \
             patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
             patch.object(transcription, "_mem_available_bytes", return_value=16 * 1024**3), \
             patch.object(transcription.time, "sleep") as sleep:
            code = transcription._run_child(["child"], io.BytesIO(), 1, monitor_memory=True)

        self.assertEqual(code, 0)
        self.assertEqual(child.polls, 3)
        self.assertTrue(all(call.args[0] <= 0.1 for call in sleep.call_args_list))

    def test_cpu_cli_uses_same_large_v3_with_gpu_disabled(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            fake_model(model)
            captured = {}

            def run(command, **kwargs):
                captured["command"] = command
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({
                    "result": {"language": "en"}, "transcription": []
                }))
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, kill=lambda: None,
                                             wait=lambda: 0, communicate=lambda timeout: None)

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_available_bytes", return_value=10 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                result = transcription._transcrever_amd(root / "input.wav", use_gpu=False)

            self.assertEqual(result["backend"], "cpu")
            self.assertEqual(captured["command"][captured["command"].index("--model") + 1], str(model))
            self.assertEqual(captured["command"][captured["command"].index("--threads") + 1], "2")
            self.assertIn("--no-gpu", captured["command"])
            self.assertEqual(captured["command"][captured["command"].index("--max-context") + 1], "0")

    def test_detailed_amd_json_keeps_mean_token_probability_per_word(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            fake_model(model)

            def run(command, **kwargs):
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({
                    "result": {"language": "en"},
                    "transcription": [{"offsets": {"from": 0, "to": 500}, "text": " hello", "tokens": [
                        {"text": " he", "p": 0.8}, {"text": "llo", "p": 0.6},
                    ]}],
                }))
                kwargs["stderr"].write(b"FILMCRAFT_GPU_REQUIRED: Vulkan0|AMD Radeon Graphics\n")
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, kill=lambda: None,
                                             wait=lambda: 0, communicate=lambda timeout: None)

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_available_bytes", return_value=10 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                result = transcription._transcrever_amd(root / "input.wav", word_timestamps=True)

            self.assertEqual(result["words"], [{"start": 0.0, "end": 0.5, "text": " hello",
                                                "p": 0.7, "timestamp_type": "estimated"}])

    def test_token_probability_ignores_timestamp_and_special_token_ids(self):
        row = {"tokens": [
            {"id": 100, "text": " hel", "p": 0.4},
            {"id": 50362, "text": "timestamp-placeholder", "p": 1.0},
            {"id": 50257, "text": "eot-placeholder", "p": 1.0},
            {"id": 101, "text": "lo", "p": 0.6},
        ]}
        self.assertEqual(transcription._token_probability(row), 0.5)

    def test_cancel_during_isolation_never_starts_asr(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "input.wav")
            with patch.dict("os.environ", {"FILMCRAFT_VOICE_ISOLATION": "demucs"}), \
                 patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=transcription.TranscriptionCancelled()), \
                 patch.object(transcription, "_transcrever_amd", return_value={"language":"en","segments":[],"words":[]}) as asr:
                with self.assertRaises(transcription.TranscriptionCancelled):
                    transcription.transcrever_audio(source)
                asr.assert_not_called()
    def test_bounded_log_keeps_all_bytes_through_limit(self):
        for size in (8193, 16_384):
            with self.subTest(size=size), tempfile.TemporaryFile() as log:
                expected = b"m" * size
                log.write(expected)
                self.assertEqual(transcription._bounded_log(log), expected.decode())

    def test_cli_writes_detailed_json_atomically(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "in.wav", Path(folder) / "out.json"
            wav(source)
            result = {"language": "pt", "backend": "amd", "segments": [], "words": [], "isolated": True}
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch.object(transcription, "transcrever_audio_detalhado", return_value=result):
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(transcription.main([str(source), str(output)]), 0)
            self.assertEqual(json.loads(output.read_text()), result)
            self.assertEqual(list(Path(folder).glob(".out.json.*.tmp")), [])
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("Starting transcription", stderr.getvalue())

    def test_cli_preserves_existing_output_when_json_write_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "in.wav", Path(folder) / "out.json"
            wav(source)
            output.write_text("previous result\n")
            invalid = {"language": "en", "backend": "amd", "segments": [], "words": [],
                       "isolated": True, "invalid": math.nan}
            stderr = io.StringIO()
            with patch.object(transcription, "transcrever_audio_detalhado", return_value=invalid), \
                 redirect_stderr(stderr):
                self.assertEqual(transcription.main([str(source), str(output)]), 1)
            self.assertEqual(output.read_text(), "previous result\n")
            self.assertEqual(list(Path(folder).glob(".out.json.*.tmp")), [])
            self.assertIn("Transcription failed", stderr.getvalue())

    def test_sigterm_cancellation_kills_and_waits_for_whisper_child(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            model.write_bytes(transcription._MODEL_MAGIC.to_bytes(4, "little"))
            calls = []

            class Child:
                returncode = None

                def communicate(self, timeout):
                    raise transcription.TranscriptionCancelled()

                def poll(self):
                    return self.returncode

                def kill(self):
                    calls.append("kill")
                    self.returncode = -9

                def wait(self):
                    calls.append("wait")
                    return self.returncode

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "_mem_available_bytes", side_effect=[
                     16 * 1024**3, transcription.TranscriptionCancelled()
                 ]), \
                 patch.object(transcription.subprocess, "Popen", return_value=Child()) as popen:
                with self.assertRaises(transcription.TranscriptionCancelled):
                    transcription._transcrever_amd(root / "input.wav")

            self.assertFalse(popen.call_args.kwargs["shell"])
            self.assertEqual(calls, ["kill", "wait"])

    def test_isolates_then_consumes_segments_before_temporary_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "source.wav")
            self._test_isolation(source)

    def test_original_audio_is_asr_default_when_demucs_succeeds(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, isolated = root / "source.wav", None
            original_pcm = b"\x10\x00\xf0\xff" * 16_000
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(16_000)
                audio.writeframes(original_pcm)
            captured = {}

            def isolate(_source, destination):
                nonlocal isolated
                isolated = wav(destination)
                return isolated

            def transcribe(audio_path, word_timestamps=False, *, use_gpu=True):
                with wave.open(str(audio_path), "rb") as audio:
                    captured["rate"] = audio.getframerate()
                    captured["channels"] = audio.getnchannels()
                    captured["pcm"] = audio.readframes(audio.getnframes())
                return {"language": "en", "segments": [], "words": []}

            with patch.dict("os.environ", {}, clear=True), \
                 patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=isolate), \
                 patch.object(transcription, "_transcrever_amd", side_effect=transcribe):
                result = transcription.transcrever_audio_detalhado(source)

            self.assertEqual((captured["rate"], captured["channels"]), (16_000, 1))
            self.assertEqual(hashlib.sha256(captured["pcm"]).digest(), hashlib.sha256(original_pcm).digest())
            self.assertFalse(result["isolated"])
            self.assertFalse(result["isolation_available"])
            self.assertEqual(result["asr_input"], "original")
            self.assertIsNone(isolated)

    def test_isolated_audio_is_used_only_if_original_decode_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, isolated = root / "source.wav", None
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(2)
                audio.setsampwidth(2)
                audio.setframerate(48_000)
                audio.writeframes(b"\x00\x00\x00\x00" * 48_000)
            captured = {}

            def isolate(_source, destination):
                nonlocal isolated
                isolated = wav(destination)
                return isolated

            def transcribe(audio_path, word_timestamps=False, *, use_gpu=True):
                captured["path"] = audio_path
                return {"language": "en", "segments": [], "words": []}

            with patch.dict("os.environ", {"FILMCRAFT_VOICE_ISOLATION": "demucs"}), \
                 patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=isolate), \
                 patch.object(transcription, "_ler_wav_f32", side_effect=RuntimeError("original decode failed")), \
                 patch.object(transcription, "_transcrever_amd", side_effect=transcribe):
                result = transcription.transcrever_audio_detalhado(source)

            self.assertEqual(captured["path"], isolated)
            self.assertTrue(result["isolated"])
            self.assertTrue(result["isolation_available"])
            self.assertEqual(result["asr_input"], "isolated")
            self.assertNotIn("asr_input_fallback_reason", result)

    def test_original_stereo_is_prepared_as_mono_16k_with_same_duration(self):
        import numpy as np

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "stereo.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(2)
                audio.setsampwidth(2)
                audio.setframerate(48_000)
                audio.writeframes(b"\x01\x00\xff\xff" * 48_000)
            captured = {}

            def isolate(_source, destination):
                return wav(destination, seconds=1)

            def transcribe(audio_path, word_timestamps=False, *, use_gpu=True):
                with wave.open(str(audio_path), "rb") as audio:
                    captured["rate"] = audio.getframerate()
                    captured["channels"] = audio.getnchannels()
                    captured["frames"] = audio.getnframes()
                return {"language": "en", "segments": [], "words": []}

            with patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=isolate), \
                 patch.object(transcription, "_ler_wav_f32", return_value=np.full(16_000, 0.25, dtype=np.float32)) as read_original, \
                 patch.object(transcription, "_transcrever_amd", side_effect=transcribe):
                result = transcription.transcrever_audio_detalhado(source)

            read_original.assert_called_once_with(source)
            self.assertEqual(captured, {"rate": 16_000, "channels": 1, "frames": 16_000})
            self.assertEqual(result["asr_input"], "original")
            self.assertFalse(result["isolated"])

    def _test_isolation(self, source):
        isolated_path, asr_path = None, None

        def isolate(_source, destination):
            nonlocal isolated_path
            isolated_path = wav(destination)
            return isolated_path

        def segments(audio):
            nonlocal asr_path
            asr_path = audio
            self.assertTrue(audio.exists())
            yield {"start": -0.2, "end": 3.0, "text": " hello "}
            yield {"start": 1.0, "end": 2.4, "text": " there "}

        with patch.dict("os.environ", {"FILMCRAFT_VOICE_ISOLATION": "demucs"}), \
             patch.object(transcription, "_selecionar_backend", return_value="amd"), \
             patch.object(transcription, "isolar_voz", side_effect=isolate), \
             patch.object(transcription, "_transcrever_amd",
                          side_effect=lambda p, word_timestamps=False, *, use_gpu=True: {
                              "language": "en", "segments": segments(p), "words": []}):
            result = transcription.transcrever_audio_detalhado(source)

        self.assertTrue(result["isolated"])
        self.assertTrue(result["isolation_available"])
        self.assertEqual(result["asr_input"], "isolated")
        self.assertEqual(result["segments"], [
            {"start": 0.0, "end": 2.0, "text": "hello"},
            {"start": 1.0, "end": 2.0, "text": "there"},
        ])
        self.assertEqual(set(result["segments"][0]), {"start", "end", "text"})
        self.assertIsNotNone(isolated_path)
        self.assertFalse(isolated_path.exists())
        self.assertIsNotNone(asr_path)
        self.assertFalse(asr_path.exists())

    def test_public_api_keeps_three_field_segment_list(self):
        expected = [{"start": 0.0, "end": 1.0, "text": "hello"}]
        with patch.object(transcription, "_transcrever_audio",
                          return_value={"segments": expected, "words": [], "language": "en",
                                        "backend": "amd", "isolated": True}):
            self.assertIs(transcription.transcrever_audio(Path("input.wav")), expected)

    def test_isolation_failure_falls_back_to_original_and_cleanup_survives_asr_error(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "source.wav")
            observed = {}

            def transcribe(audio_path, word_timestamps=False, *, use_gpu=True):
                with wave.open(str(audio_path), "rb") as audio:
                    observed["channels"] = audio.getnchannels()
                    observed["rate"] = audio.getframerate()
                return {"language": "en", "segments": [], "words": []}

            with patch.dict("os.environ", {"FILMCRAFT_VOICE_ISOLATION": "demucs"}), \
                 patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=RuntimeError("isolation failed")), \
                 patch.object(transcription, "_transcrever_amd", side_effect=transcribe) as asr:
                with self.assertLogs(transcription._LOG.name, level="WARNING") as logs:
                    result = transcription.transcrever_audio_detalhado(source)

            self.assertNotEqual(asr.call_args.args[0], source)
            self.assertEqual(observed, {"channels": 1, "rate": 16_000})
            self.assertFalse(result["isolated"])
            self.assertFalse(result["isolation_available"])
            self.assertEqual(result["asr_input"], "original")
            self.assertIn("preparing original WAV", logs.output[0])

    def test_asr_failure_removes_isolated_wav(self):
        with tempfile.TemporaryDirectory() as folder:
            source = wav(Path(folder) / "source.wav")
            asr_audio = None

            def isolate(_source, destination):
                return wav(destination)

            def fail_asr(audio, word_timestamps=False, *, use_gpu=True):
                nonlocal asr_audio
                asr_audio = audio
                raise RuntimeError("GPU required")

            with patch.dict("os.environ", {"FILMCRAFT_VOICE_ISOLATION": "demucs"}), \
                 patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=isolate), \
                 patch.object(transcription, "_transcrever_amd", side_effect=fail_asr):
                with self.assertRaisesRegex(RuntimeError, "GPU required"):
                    transcription.transcrever_audio(source)

            self.assertIsNotNone(asr_audio)
            self.assertNotEqual(asr_audio, source)
            self.assertFalse(asr_audio.exists())

    def test_amd_requires_gpu_marker_and_requests_large_v3_auto_transcription(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model, audio = root / "whisper-cli", root / "large-v3.bin", wav(root / "input.wav")
            executable.touch()
            fake_model(model)
            captured = {}

            def run(command, **kwargs):
                captured["command"] = command
                captured["shell"] = kwargs["shell"]
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({"result": {"language": "en"}, "transcription": [
                    {"offsets": {"from": 250, "to": 900}, "text": " hello "}
                ]}))
                kwargs["stderr"].write(b"FILMCRAFT_GPU_REQUIRED: Vulkan0|AMD Radeon Graphics\n" + b"x" * 20_000)
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, kill=lambda: None, wait=lambda: 0, communicate=lambda timeout: None)

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_available_bytes", return_value=10 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                result = transcription._transcrever_amd(audio)

            self.assertEqual(result["language"], "en")
            self.assertEqual(result["segments"], [{"start": 0.25, "end": 0.9, "text": " hello "}])
            command = captured["command"]
            self.assertEqual(command[command.index("--language") + 1], "auto")
            self.assertEqual(command[command.index("--model") + 1], str(model))
            self.assertNotIn("--translate", command)
            self.assertNotIn("--no-gpu", command)
            self.assertNotIn("--no-prints", command)
            self.assertEqual(command[command.index("--threads") + 1], "2")
            self.assertEqual(command[command.index("--max-context") + 1], "0")
            self.assertFalse(captured["shell"])

    def test_amd_detailed_mode_returns_language_and_word_segments(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model, source = root / "whisper-cli", root / "large-v3.bin", wav(root / "input.wav")
            executable.touch()
            fake_model(model)
            captured = {}

            def run(command, **kwargs):
                captured["command"] = command
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(json.dumps({
                    "result": {"language": "pt"},
                    "transcription": [{"offsets": {"from": 0, "to": 500}, "text": " Olá"}],
                }))
                kwargs["stderr"].write(b"FILMCRAFT_GPU_REQUIRED: Vulkan0|AMD Radeon Graphics\n")
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, kill=lambda: None, wait=lambda: 0, communicate=lambda timeout: None)

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_available_bytes", return_value=10 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run), \
                 patch.object(transcription, "_selecionar_backend", return_value="amd"), \
                 patch.object(transcription, "isolar_voz", side_effect=RuntimeError("no separator")):
                result = transcription.transcrever_audio_detalhado(source)

            self.assertEqual(result["language"], "pt")
            self.assertEqual(result["backend"], "amd")
            self.assertFalse(result["isolated"])
            self.assertEqual(result["segments"], [{"start": 0.0, "end": 0.5, "text": "Olá"}])
            self.assertEqual(result["words"], [{"start": 0.0, "end": 0.5, "text": "Olá",
                                                "timestamp_type": "estimated"}])
            self.assertEqual(captured["command"][captured["command"].index("-ml") + 1], "1")
            self.assertIn("-sow", captured["command"])
            self.assertEqual(captured["command"][captured["command"].index("-ml") + 1], "1")
            self.assertIn("-sow", captured["command"])

    def test_invalid_segment_raises_instead_of_being_discarded(self):
        with self.assertRaisesRegex(ValueError, "segment 0.*invalid timestamp"):
            transcription._validar_segments([{"start": math.nan, "end": 1, "text": "bad"}], 2.0)

    def test_amd_rejects_oversized_json(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            fake_model(model)

            def run(command, **kwargs):
                prefix = Path(command[command.index("--output-file") + 1])
                prefix.with_suffix(".json").write_text(" " * 11)
                kwargs["stderr"].write(b"FILMCRAFT_GPU_REQUIRED: Vulkan0|AMD Radeon Graphics\n")
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, kill=lambda: None, wait=lambda: 0, communicate=lambda timeout: None)

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_MAX_JSON_BYTES", 10), \
                 patch.object(transcription, "_mem_available_bytes", return_value=10 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                with self.assertRaisesRegex(RuntimeError, "JSON exceeds size limit"):
                    transcription._transcrever_amd(root / "input.wav")

    def test_amd_rejects_success_without_physical_gpu_confirmation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            executable, model = root / "whisper-cli", root / "large-v3.bin"
            executable.touch()
            fake_model(model)

            def run(command, **kwargs):
                kwargs["stderr"].write(b"CPU backend\n")
                return types.SimpleNamespace(returncode=0, poll=lambda: 0, kill=lambda: None, wait=lambda: 0, communicate=lambda timeout: None)

            with patch.object(transcription, "WHISPER_CLI", executable), \
                 patch.object(transcription, "WHISPER_MODEL", model), \
                 patch.object(transcription, "_EXPECTED_MODEL_SIZE", 4), \
                 patch.object(transcription, "_mem_available_bytes", return_value=10 * 1024**3), \
                 patch.object(transcription.subprocess, "Popen", side_effect=run):
                with self.assertRaisesRegex(RuntimeError, "physical Vulkan GPU"):
                    transcription._transcrever_amd(root / "input.wav")

    def test_nvidia_uses_selected_language_and_auto_for_cuda_transcription(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "stereo.wav"
            with wave.open(str(source), "wb") as audio:
                audio.setnchannels(2)
                audio.setsampwidth(2)
                audio.setframerate(48000)
                audio.writeframes(b"\0\0\0\0" * 48000)
            calls = {}

            class Model:
                def __init__(self, name, **options):
                    calls["model"] = (name, options)

                def transcribe(self, samples, **options):
                    calls["samples"] = samples
                    calls["task"] = options["task"]
                    calls["language"] = options["language"]
                    calls["word_timestamps"] = options["word_timestamps"]
                    calls["condition_on_previous_text"] = options["condition_on_previous_text"]
                    word = types.SimpleNamespace(start=0.1, end=0.5, word=" hello ", probability=0.8)
                    segment = types.SimpleNamespace(start=0, end=1, text=" hello ", words=[word])
                    return iter([segment]), types.SimpleNamespace(language="en")

            modules = {"ctranslate2": types.SimpleNamespace(get_cuda_device_count=lambda: 1),
                       "faster_whisper": types.SimpleNamespace(WhisperModel=Model)}
            real_import = builtins.__import__

            def mocked_import(name, *args, **kwargs):
                if name == "scipy.signal":
                    return types.SimpleNamespace(resample_poly=lambda samples, _up, down: samples[::down])
                return modules[name] if name in modules else real_import(name, *args, **kwargs)

            with patch("builtins.__import__", side_effect=mocked_import), \
                 patch.dict("os.environ", {"FILMCRAFT_VOICE_LANGUAGE": "pt"}), \
                 patch.object(transcription, "_selecionar_backend", return_value="nvidia"), \
                 patch.object(transcription, "_mem_total_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "_mem_available_bytes", return_value=16 * 1024**3), \
                 patch.object(transcription, "isolar_voz", side_effect=RuntimeError("no separator")):
                result = transcription.transcrever_audio_detalhado(source)
                self.assertEqual(calls["language"], "pt")
                with patch.dict("os.environ", {"FILMCRAFT_VOICE_LANGUAGE": "auto"}):
                    transcription.transcrever_audio_detalhado(source)

            self.assertEqual(calls["model"], ("large-v3", {"device": "cuda", "compute_type": "float16"}))
            self.assertEqual(calls["task"], "transcribe")
            self.assertIsNone(calls["language"])
            self.assertTrue(calls["word_timestamps"])
            self.assertFalse(calls["condition_on_previous_text"])
            self.assertEqual(calls["samples"].shape, (16000,))
            self.assertEqual(calls["samples"].dtype.name, "float32")
            self.assertEqual(result["language"], "en")
            self.assertEqual(result["backend"], "nvidia")
            self.assertFalse(result["isolated"])
            self.assertEqual(result["segments"], [{"start": 0, "end": 1, "text": "hello"}])
            self.assertEqual(result["words"], [{"start": 0.1, "end": 0.5, "text": "hello",
                                                "p": 0.8, "timestamp_type": "estimated"}])


if __name__ == "__main__":
    unittest.main()
