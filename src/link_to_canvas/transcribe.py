"""Decode on the original timeline, assign overlapping words to their core chunk."""

import math
import subprocess
import wave
from pathlib import Path

from .common import digest, ffmpeg, load, save


def decode(job, source):
    pcm = job / "audio.wav"
    if not pcm.exists():
        pending = job / "audio.pending.wav"
        subprocess.run(
            [
                ffmpeg(),
                "-nostdin",
                "-loglevel",
                "error",
                "-y",
                "-copyts",
                "-start_at_zero",
                "-i",
                str(job / source["media"]),
                "-map",
                f"0:{source['audio_index']}",
                "-af",
                "aresample=async=1:first_pts=0",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(pending),
            ],
            check=True,
        )
        pending.replace(pcm)
    return pcm


def recognize(job, source, model, language, chunk_seconds, device):
    from faster_whisper import WhisperModel

    pcm = decode(job, source)
    # Model identity and chunk boundaries determine whether a checkpoint is reusable.
    cache = job / (
        "asr-" + digest(repr((model, language, chunk_seconds, device, 2)))[:16]
    )
    engine = None
    units = []
    with wave.open(str(pcm), "rb") as wav:
        rate = wav.getframerate()
        duration = wav.getnframes() / rate
        for index in range(math.ceil(duration / chunk_seconds)):
            core = index * chunk_seconds
            end = min(duration, core + chunk_seconds)
            checkpoint = cache / f"{index:05}.json"
            if not checkpoint.exists():
                if engine is None:
                    engine = WhisperModel(
                        model,
                        device=device,
                        compute_type="int8" if device == "cpu" else "default",
                    )
                import numpy as np

                start = max(0, core - 10)
                stop = min(duration, end + 10)
                wav.setpos(int(start * rate))
                audio = (
                    np.frombuffer(
                        wav.readframes(round((stop - start) * rate)), dtype="<i2"
                    ).astype("float32")
                    / 32768
                )
                segments, info = engine.transcribe(
                    audio,
                    language=language,
                    word_timestamps=True,
                    condition_on_previous_text=False,
                    vad_filter=True,
                )
                result = []
                for seg in segments:
                    words = [
                        w
                        for w in (seg.words or [])
                        if core <= start + (w.start + w.end) / 2 < end
                    ]
                    if not words:
                        continue
                    result.append(
                        dict(
                            start=round(max(core, start + words[0].start), 3),
                            end=round(min(end, start + words[-1].end), 3),
                            text="".join(w.word for w in words).strip(),
                            lang=info.language,
                        )
                    )
                save(checkpoint, dict(core=[core, end], units=result))
            units.extend(load(checkpoint)["units"])
    if not units:
        raise ValueError("没有识别到口播。请核对原声音轨、静音区间及语言。")
    return units
