# /// script
# requires-python = "==3.12.*"
# dependencies = ["mlx-audio==0.6.12", "mlx-whisper==0.4.3", "whisper-normalizer==0.1.12", "soundfile", "numpy", "scipy"]
# ///
"""speak text in rami's cloned voice, on this mac only.

    uv run --script speak.py --text "..." -o out.wav
    uv run --script speak.py --file script.txt -o out.mp3

each chunk is transcribed again and compared with the script, because the model
sometimes drops a sentence. exit code 2 means a chunk still failed after every retry.
"""
import argparse, difflib, json, re, subprocess, sys, tempfile
from math import gcd
from pathlib import Path

import mlx.core as mx
import mlx_whisper
import numpy as np
import soundfile as sf
from mlx_audio.tts.models.longcat_audiodit import longcat_audiodit as lc
from mlx_audio.tts.utils import load_model
from scipy.signal import resample_poly
from whisper_normalizer.english import EnglishTextNormalizer

MODEL = "mlx-community/LongCat-AudioDiT-3.5B-8bit"
WHISPER = "mlx-community/whisper-large-v3-turbo"
VOICE = Path.home() / ".config/rami-speak"
SR = 24000
CHARS_PER_SECOND = 12.0  # rami's natural pace, spaces not counted
MAX_CHARS = 130  # the model holds 30 s including the 17 s reference
normalize = EnglishTextNormalizer()


def letters(text):
    return len(re.sub(r"\s", "", text))


def chunks(text):
    """yield (chunk, ends_paragraph), grouping whole sentences up to MAX_CHARS."""
    for para in (p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()):
        pieces = []
        for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", para.strip())):
            while letters(s) > MAX_CHARS:
                window = s[:MAX_CHARS]
                cut = max(window.rfind(", "), window.rfind("; "), window.rfind(": ")) + 1 or window.rfind(" ")
                if cut <= 0:
                    sys.exit(f"cannot split this text: {s[:80]}")
                pieces.append(s[:cut].strip())
                s = s[cut:].strip()
            pieces.append(s)
        groups = [pieces[0]]
        for s in pieces[1:]:
            if letters(groups[-1]) + letters(s) <= MAX_CHARS:
                groups[-1] += " " + s
            else:
                groups.append(s)
        yield from ((g, i == len(groups) - 1) for i, g in enumerate(groups))


def differences(want, got):
    a, b = normalize(want).split(), normalize(got).split()
    if "".join(a) == "".join(b):
        return []
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    return [(" ".join(a[i:j]), " ".join(b[k:l])) for op, i, j, k, l in ops if op != "equal"]


def trim(audio):
    """cut silence from both ends, keeping 60 ms."""
    frame = SR // 100
    rms = np.sqrt((audio[: len(audio) // frame * frame].reshape(-1, frame) ** 2).mean(1))
    loud = np.flatnonzero(rms > 0.006)
    if not len(loud):
        return audio[:0]
    out = audio[max(0, (loud[0] - 6) * frame) : (loud[-1] + 7) * frame].copy()
    fade = np.linspace(0, 1, frame)
    out[:frame] *= fade
    out[-frame:] *= fade[::-1]
    return out


def main():
    p = argparse.ArgumentParser()
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--text")
    src.add_argument("--file", type=Path)
    p.add_argument("-o", "--out", type=Path, required=True, help=".wav or .mp3")
    p.add_argument("--speed", type=float, default=1.0, help="1.1 is faster, 0.9 is slower")
    p.add_argument("--tries", type=int, default=6)
    p.add_argument("--overwrite", action="store_true")
    a = p.parse_args()
    if a.out.exists() and not a.overwrite:
        sys.exit(f"{a.out} exists; pass --overwrite to replace it")
    todo = list(chunks(a.text or a.file.read_text()))
    if not todo:
        sys.exit("no text to speak")

    ref_text = (VOICE / "reference.txt").read_text().strip()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", VOICE / "reference.wav", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    ref = mx.array(np.frombuffer(raw, np.float32))

    # the built-in length estimate is too slow for rami, so set the length of the new text ourselves
    estimate = lc._approx_duration
    ratio = float(np.clip(ref.size / SR / estimate(lc._normalize_text(ref_text)), 1, 1.5))
    target = {}
    lc._approx_duration = lambda t, max_duration=30.0: target.get(t) or estimate(t, max_duration)

    model = load_model(MODEL)
    g = gcd(SR, 16000)
    parts, report, t = [], [], 0.0
    for n, (text, ends_paragraph) in enumerate(todo):
        best = None
        for k in range(a.tries):
            seconds = max(1.2, letters(text) / (CHARS_PER_SECOND * a.speed) * (1 + 0.04 * k))
            target.clear()
            target[lc._normalize_text(text)] = seconds / ratio
            r = next(model.generate(text=text, ref_audio=ref, ref_text=ref_text, guidance_method="apg", cfg_strength=4.0, steps=24, seed=42 + 101 * k + n))
            audio = trim(np.array(r.audio).ravel().astype(np.float32))
            heard = mlx_whisper.transcribe(resample_poly(audio, 16000 // g, SR // g).astype(np.float32), path_or_hf_repo=WHISPER, language="en")["text"].strip() if len(audio) else ""
            diff = differences(text, heard)
            wrong = sum(max(len(x.split()), len(y.split())) for x, y in diff)
            if best is None or wrong < best["wrong"]:
                best = dict(audio=audio, wrong=wrong, diff=diff, heard=heard, tries=k + 1)
            if not wrong:
                break
        # whisper can misspell a name, so allow a rare swapped word. never allow a dropped
        # word, an extra word or a changed number: those change what he said
        ok = best["wrong"] <= max(1, 0.05 * len(text.split())) and all(
            x and y and not re.search(r"\d", x + y) for x, y in best["diff"]
        )
        length = len(best["audio"]) / SR
        report.append(dict(text=text, start=round(t, 2), end=round(t + length, 2), ok=ok, tries=k + 1, differences=best["diff"]))
        print(f"[{n + 1}/{len(todo)}] {'ok' if ok else 'FAILED'} {length:.1f}s, {k + 1} tries" + (f", heard differently: {best['diff']}" if best["diff"] else ""), flush=True)
        gap = 0.0 if n == len(todo) - 1 else 0.65 if ends_paragraph else 0.3
        parts += [best["audio"], np.zeros(int(gap * SR), np.float32)]
        t += length + gap

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / "raw.wav"
        sf.write(tmp, np.concatenate(parts), SR, subtype="FLOAT")
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
        gain = min(-16 - lufs, 30) if lufs > -60 else 0
        codec = ["-b:a", "192k"] if a.out.suffix == ".mp3" else ["-c:a", "pcm_s16le"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-af", f"volume={gain}dB,alimiter=limit=0.84:level=false", "-ar", "48000", *codec, a.out], check=True)
    a.out.with_name(a.out.name + ".json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(f"{t:.1f}s -> {a.out}")
    sys.exit(0 if all(r["ok"] for r in report) else 2)


if __name__ == "__main__":
    main()
