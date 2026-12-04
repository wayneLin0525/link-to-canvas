import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from link_to_canvas.transcribe import recognize


def recognition(words):
    segment = SimpleNamespace(
        words=[
            SimpleNamespace(word=text, start=start, end=start + 0.4)
            for text, start in words
        ]
    )
    return [segment], SimpleNamespace(language="en")


class CheckpointTests(unittest.TestCase):
    def test_interrupted_overlap_resumes_without_duplicate_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            with wave.open(str(job / "audio.wav"), "wb") as audio:
                audio.setparams((1, 2, 16000, 0, "NONE", "PCM"))
                audio.writeframes(bytes(22 * 16000 * 2))
            settings = (job, {"audio_index": 0}, "test-model", "en", 10, "cpu")
            first = recognition([("one", 1), (" two", 11)])
            second = recognition([("one", 1), (" two", 11), (" three", 21)])
            last = recognition([("two", 1), (" three", 11)])
            with patch("faster_whisper.WhisperModel") as model:
                model.return_value.transcribe.side_effect = [
                    first,
                    InterruptedError,
                    second,
                    last,
                ]
                with self.assertRaises(InterruptedError):
                    recognize(*settings)
                checkpoint = next(job.glob("asr-*/00000.json"))
                stamp = checkpoint.stat().st_mtime_ns
                units = recognize(*settings)
                self.assertEqual(checkpoint.stat().st_mtime_ns, stamp)
                self.assertEqual([u["text"] for u in units], ["one", "two", "three"])
                self.assertEqual([u["start"] for u in units], [1, 11, 21])
                model.reset_mock()
                self.assertEqual(recognize(*settings), units)
                model.assert_not_called()
