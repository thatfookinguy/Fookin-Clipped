"""Modal GPU worker for Fookin Clipped.

Deploy once (from a machine with your Modal token):
    pip install modal
    modal token new          # or set MODAL_TOKEN_ID / MODAL_TOKEN_SECRET
    modal deploy modal_worker.py

Then set in the engine .env:
    MODAL_TRANSCRIBE_URL=https://<your-workspace>--fookin-clipped-transcribe.modal.run

Runs Whisper large-v3 on a T4 GPU: a 30-min video transcribes in ~1-2 min
instead of 15+ on CPU, with noticeably better caption accuracy. You pay
per second of GPU time only while a job runs.
"""

import modal

app = modal.App("fookin-clipped")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("faster-whisper", "fastapi[standard]")
)


@app.function(image=image, gpu="T4", timeout=1800, scaledown_window=120)
@modal.fastapi_endpoint(method="POST")
def transcribe(payload: dict):
    """Accept {audio_url} or {audio_base64, filename}; return segments."""
    import base64
    import tempfile
    import urllib.request
    from pathlib import Path

    from faster_whisper import WhisperModel

    if payload.get("audio_url"):
        data = urllib.request.urlopen(payload["audio_url"], timeout=300).read()
    else:
        data = base64.b64decode(payload["audio_base64"])
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as fh:
        fh.write(data)
        path = fh.name
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    segments, info = model.transcribe(path, word_timestamps=True, vad_filter=True)
    out = []
    for seg in segments:
        out.append({
            "start": seg.start, "end": seg.end, "text": seg.text.strip(),
            "words": [{"start": w.start, "end": w.end, "word": w.word}
                      for w in (seg.words or [])],
        })
    Path(path).unlink(missing_ok=True)
    return {"segments": out, "language": info.language,
            "text": " ".join(s["text"] for s in out)}
