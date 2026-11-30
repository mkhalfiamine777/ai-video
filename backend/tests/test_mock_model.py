"""MOCK_MODEL tests. Run in a subprocess: test_routes.py swaps engine.generator
in sys.modules at collection time, and MOCK_MODEL is read at import time."""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent

# Make any `import torch` / `import diffusers` fail, to prove they're never needed.
BLOCK = "import sys; sys.modules['torch'] = None; sys.modules['diffusers'] = None\n"


def _run(code: str, mock: bool) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "MOCK_MODEL"}
    if mock:
        env["MOCK_MODEL"] = "1"
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", BLOCK + textwrap.dedent(code)],
        cwd=BACKEND, env=env, capture_output=True, text=True, timeout=120,
    )


def test_mock_model_generates_placeholder_mp4_without_torch():
    r = _run("""
        import io, imageio
        from engine.generator import VideoGenerator, VRAM_PROFILES
        gen = VideoGenerator()
        gen.load_model()
        steps = []
        frames = gen.generate("a cat", profile="ultra_safe",
                              on_progress=lambda c, t: steps.append((c, t)))
        n = VRAM_PROFILES["ultra_safe"]["num_frames"]
        assert frames.shape == (n, 64, 64, 3), frames.shape
        assert frames.dtype.name == "uint8"
        assert steps[-1] == (30, 30)
        h = gen.health()
        assert h["model_loaded"] is True and h["mock"] is True
        buf = io.BytesIO()
        imageio.mimsave(buf, frames, format="mp4", fps=8)
        data = buf.getvalue()
        assert data[4:8] == b"ftyp", data[:16]
        assert len(data) < 50_000, len(data)
        print("OK")
    """, mock=True)
    assert r.returncode == 0, r.stderr
    assert "OK" in r.stdout


def test_default_still_requires_torch():
    r = _run("import engine.generator", mock=False)
    assert r.returncode != 0
    assert "torch" in r.stderr
