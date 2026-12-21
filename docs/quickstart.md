# CPU quickstart

Verify the real NudeNet model without connecting to a camera. Use a fresh
checkout on Linux with Git, Python 3.11 or 3.12, venv, FFmpeg and ffprobe.

```bash
git clone https://github.com/willtheorangeguy/camera-nudity-detector.git
cd camera-nudity-detector
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r cpu.txt
python -m pip download --only-binary=:all: --no-deps --require-hashes -r model.txt
python install_model.py nudenet-3.4.2-py3-none-any.whl
python worker.py smoke --config config/example.toml
```

Expect `CPUExecutionProvider`. The installer extracts the pinned model once.
The smoke test checks its digest, labels and output, then verifies which
provider ran a convolution. It leaves recordings and the ledger untouched.

Continue with [Getting started](./getting-started.md) in the same shell.
For a disconnected host or CUDA, use [Installation](./installation.md).
