<!-- Logo -->
<h1 align="center">camera-nudity-detector</h1>

<!-- Tagline -->
<h4 align="center">A local worker that checks closed security-camera clips for visible nudity before archiving them.</h4>

<!-- Badges -->
<div align="center">
  <a href="https://github.com/willtheorangeguy/camera-nudity-detector/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/willtheorangeguy/camera-nudity-detector/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="GitHub Issues" src="https://img.shields.io/github/issues/willtheorangeguy/camera-nudity-detector">
  <img alt="GitHub Pull Requests" src="https://img.shields.io/github/issues-pr/willtheorangeguy/camera-nudity-detector">
  <img alt="License" src="https://img.shields.io/github/license/willtheorangeguy/camera-nudity-detector">
</div>

<!-- Nav -->
<p align="center">
  <a href="#key-features">Key Features</a> •
  <a href="#installation">Installation</a> •
  <a href="#usage">Usage</a> •
  <a href="#documentation">Documentation</a> •
  <a href="#support">Support</a> •
  <a href="#contributing">Contributing</a> •
  <a href="#license">License</a>
</p>

This worker sits between [camera-scripts](https://github.com/willtheorangeguy/camera-scripts)
and your recording archive. FFmpeg closes each MKV in private storage. The
worker samples frames locally with NudeNet and ONNX Runtime, then publishes
clean clips into the dated archive used by
[camera-review](https://github.com/willtheorangeguy/camera-review).

**Review mode is the default.** Matches stay in private quarantine. Missed
detections can reach the archive, so test against an isolated directory before
connecting a shared folder. Automatic deletion is opt-in and irreversible.

## Key Features

- Scans finalized MKVs offline on CPU or NVIDIA CUDA.
- Samples four frames per second by default with per-camera overrides.
- Checks repeated detections of the same class across time.
- Keeps incomplete scans private and recovers interrupted jobs with SQLite.
- Reports queue age, failures, disk space and the active inference provider.
- Includes systemd units, recorder integration and optional Healthchecks pings.

## Installation

For a local smoke test, use Python 3.11 or 3.12 with FFmpeg and ffprobe on Linux.

```bash
git clone https://github.com/willtheorangeguy/camera-nudity-detector.git
cd camera-nudity-detector
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r cpu.txt
python -m pip download --no-deps --require-hashes -r model.txt
python install_model.py nudenet-3.4.2-py3-none-any.whl
python worker.py smoke --config config/example.toml
```

This checks the model without accessing recordings or starting a service.
See [Installation](docs/installation.md) for offline and GPU setup.

## Usage

Start with the [one-camera rollout](docs/getting-started.md) and
[example configuration](config/example.toml). After installation, check the
queue and review flagged clips as the service account.

```bash
cd /opt/moderation
.venv/bin/python worker.py status
.venv/bin/python worker.py list
.venv/bin/python worker.py failures
```

## Documentation

[Overview](docs/index.md) · [Getting started](docs/getting-started.md) ·
[Installation](docs/installation.md) · [Configuration](docs/configuration.md) ·
[Architecture](docs/architecture.md) · [Benchmarks](docs/benchmark.md) ·
[Development](docs/development.md)

## Support

File an [issue](https://github.com/willtheorangeguy/camera-nudity-detector/issues/new/choose). Please redact camera URLs and use synthetic examples.

## Contributing

Contributions welcome. See the org-wide [Contributing Guide](https://github.com/willtheorangeguy/.github/blob/main/CONTRIBUTING.md) and [Code of Conduct](https://github.com/willtheorangeguy/.github/blob/main/CODE_OF_CONDUCT.md).

## License

MIT — see [`LICENSE.md`](LICENSE.md).

NudeNet weights are downloaded separately and retain their upstream license.
