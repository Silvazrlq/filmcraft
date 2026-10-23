import io
import signal
import sys
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import isolation
from isolation import isolar_voz, main


class Tensor:
    def __init__(self, data):
        self.data = np.asarray(data)

    def unsqueeze(self, axis):
        return Tensor(np.expand_dims(self.data, axis))

    def to(self, _device):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self.data

    def __getitem__(self, key):
        return Tensor(self.data[key])

    def mean(self, axis=None):
        return Tensor(np.mean(self.data, axis=axis))

    def std(self):
        return Tensor(np.std(self.data, ddof=1))

    def __add__(self, other):
        return Tensor(self.data + (other.data if isinstance(other, Tensor) else other))

    def __sub__(self, other):
        return Tensor(self.data - (other.data if isinstance(other, Tensor) else other))

    def __truediv__(self, other):
        return Tensor(self.data / (other.data if isinstance(other, Tensor) else other))

    def __mul__(self, other):
        return Tensor(self.data * (other.data if isinstance(other, Tensor) else other))


class FakeModel:
    sources = ["drums", "bass", "other", "vocals"]
    samplerate = 44_100
    audio_channels = 2

    def eval(self):
        return self

    def to(self, _device):
        return self


class IsolationTests(unittest.TestCase):
    def write_input(self, path, *, channels=2, rate=8_000, frames=800, width=2, sample=8_192):
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(channels)
            wav.setsampwidth(width)
            wav.setframerate(rate)
            values = np.resize(np.atleast_1d(sample), frames)
            payload = (np.repeat(values, channels).astype("<i2").tobytes()
                       if width == 2 else bytes(frames * channels * width))
            wav.writeframes(payload)

    def fake_runtime(self, *, fail=False, nonfinite=False, verify_normalization=False):
        def convert(audio, from_rate, to_rate, channels):
            values = audio.data if isinstance(audio, Tensor) else np.asarray(audio)
            if values.ndim == 3:
                values = values[0]
            source_channels = values.shape[-2]
            if source_channels == 1 and channels == 2:
                values = np.repeat(values, 2, axis=0)
            elif source_channels == 2 and channels == 1:
                values = values.mean(axis=0, keepdims=True)
            out_frames = round(values.shape[-1] * to_rate / from_rate)
            old_x = np.arange(values.shape[-1]) / from_rate
            new_x = np.arange(out_frames) / to_rate
            converted = np.stack([np.interp(new_x, old_x, channel) for channel in values])
            return Tensor(converted)

        def apply_model(_model, mix, **kwargs):
            if fail:
                raise RuntimeError("model failure")
            self.assertEqual(kwargs["device"], "cpu")
            if verify_normalization:
                self.assertAlmostEqual(float(mix.data.mean()), 0.0, places=5)
                self.assertAlmostEqual(float(mix.data.std(ddof=1)), 1.0, delta=1e-4)
            frames = mix.data.shape[-1]
            stems = np.zeros((1, 4, 2, frames), dtype=np.float32)
            stems[:, 3] = np.nan if nonfinite else 0.5
            return Tensor(stems)

        torch = SimpleNamespace(
            from_numpy=lambda values: Tensor(values),
            set_num_threads=lambda count: self.assertEqual(count, 2),
            no_grad=lambda: __import__("contextlib").nullcontext(),
        )

        def get_model(name):
            self.assertEqual(name, "htdemucs")
            return FakeModel()

        return np, torch, get_model, apply_model, convert

    def test_cli_delegates_to_isolation_and_is_quiet_on_success(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("isolation.isolar_voz") as isolate, \
             patch("sys.stdout", stdout), patch("sys.stderr", stderr):
            self.assertEqual(main(["input.wav", "output.wav"]), 0)
        isolate.assert_called_once_with(Path("input.wav"), Path("output.wav"))
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")

    def test_cli_reports_failure_without_traceback_or_audio_dump(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("isolation.isolar_voz", side_effect=RuntimeError("numpy array([1, 2]) secret lyric")), \
             patch("sys.stdout", stdout), patch("sys.stderr", stderr):
            self.assertEqual(main(["input.wav", "output.wav"]), 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("RuntimeError", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())
        self.assertNotIn("numpy", stderr.getvalue())
        self.assertNotIn("secret lyric", stderr.getvalue())

    def test_cli_process_rejects_bad_wav_without_loading_demucs_or_dumping_data(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "bad.wav", Path(folder) / "voice.wav"
            self.write_input(source, width=1)
            result = subprocess.run([sys.executable, str(Path(__file__).parent / "isolation.py"),
                                     str(source), str(target)], capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("ValueError", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("numpy", result.stderr)
        self.assertFalse(target.exists())

    def test_cli_sigterm_exits_without_traceback(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("isolation.isolar_voz", side_effect=lambda *_: isolation._exit_on_sigterm(signal.SIGTERM, None)), \
             patch("sys.stdout", stdout), patch("sys.stderr", stderr):
            with self.assertRaises(SystemExit) as raised:
                main(["input.wav", "output.wav"])
        self.assertEqual(raised.exception.code, 128 + signal.SIGTERM)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")

    def test_outputs_finite_mono_pcm16_at_16khz_with_same_duration(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "input.wav", Path(folder) / "voice.wav"
            self.write_input(source, channels=2, rate=8_000, frames=800, sample=(8_192, -8_192))
            with patch("isolation._load_runtime", return_value=self.fake_runtime(verify_normalization=True)):
                self.assertEqual(isolar_voz(source, target), target)

            with wave.open(str(target), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 16_000))
                self.assertEqual(wav.getnframes(), 1_600)
                samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
            self.assertTrue(np.isfinite(samples).all())
            self.assertTrue(np.all(samples == samples[0]))
            self.assertTrue(np.all((samples > 0) & (samples < 8_192)))

    def test_accepts_mono_input(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "input.wav", Path(folder) / "voice.wav"
            self.write_input(source, channels=1, rate=16_000, frames=1_000)
            with patch("isolation._load_runtime", return_value=self.fake_runtime()):
                isolar_voz(source, target)
            with wave.open(str(target), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 16_000))
                self.assertEqual(wav.getnframes(), 1_000)

    def test_rejects_non_pcm16_without_loading_demucs(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "input.wav", Path(folder) / "voice.wav"
            self.write_input(source, width=1)
            with patch("isolation._load_runtime") as runtime:
                with self.assertRaisesRegex(ValueError, "PCM16"):
                    isolar_voz(source, target)
                runtime.assert_not_called()
            self.assertFalse(target.exists())

    def test_rejects_overwriting_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.wav"
            self.write_input(source)
            with self.assertRaisesRegex(ValueError, "same file"):
                isolar_voz(source, source)

    def test_reports_model_failure_without_creating_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "input.wav", Path(folder) / "voice.wav"
            self.write_input(source)
            with patch("isolation._load_runtime", return_value=self.fake_runtime(fail=True)):
                with self.assertRaisesRegex(RuntimeError, "Demucs vocal isolation failed"):
                    isolar_voz(source, target)
            self.assertFalse(target.exists())

    def test_rejects_nonfinite_model_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "input.wav", Path(folder) / "voice.wav"
            self.write_input(source)
            with patch("isolation._load_runtime", return_value=self.fake_runtime(nonfinite=True)):
                with self.assertRaisesRegex(ValueError, "non-finite"):
                    isolar_voz(source, target)
            self.assertFalse(target.exists())

    def test_rejects_duration_and_memory_limits_before_readframes(self):
        cases = ((16_000, 1, 16_000 * 601, "10-minute"),
                 (384_000, 2, 384_000 * 180, "128 MiB"))
        for rate, channels, frames, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as folder:
                wav = MagicMock()
                wav.__enter__.return_value = wav
                wav.getnchannels.return_value = channels
                wav.getsampwidth.return_value = 2
                wav.getframerate.return_value = rate
                wav.getnframes.return_value = frames
                wav.getcomptype.return_value = "NONE"
                source, target = Path(folder) / "large.wav", Path(folder) / "voice.wav"
                with patch("isolation.wave.open", return_value=wav):
                    with self.assertRaisesRegex(ValueError, message):
                        isolar_voz(source, target)
                wav.readframes.assert_not_called()


if __name__ == "__main__":
    unittest.main()
