# Development

Use Python 3.11 or 3.12 with FFmpeg, ffprobe and ShellCheck. Run from the
repository root in a virtual environment.

```bash
python -m pip install -r cpu.txt
python -m pip download --no-deps --require-hashes -r model.txt
python install_model.py nudenet-3.4.2-py3-none-any.whl
python -m unittest discover -s tests -v
shellcheck --severity=warning scripts/*
```

Install the model once per checkout. Without it the real inference test skips.
Tests generate synthetic clips in temporary directories. Linux exercises
recorder descriptor checks and cross-filesystem publication with /dev/shm.
CI runs both Python versions with the pinned model.

Documentation uses the shared willtheorangeguy MkDocs configuration.
Pull requests run documentation lint for changed pages. The [Docs workflow](./ci-cd.md) publishes qualifying pushes to GitHub Pages.
See [Testing](./testing.md) for focused checks.
