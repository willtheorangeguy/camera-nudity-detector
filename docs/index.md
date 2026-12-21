# camera-nudity-detector

Screen finalized MKVs before they reach a shared archive. The worker runs
locally alongside [camera-scripts](https://github.com/willtheorangeguy/camera-scripts).
Use it when you control both the recorder and the archive.

## Key features

- Sample video in memory with CPU or CUDA inference.
- Set sampling rates and detection thresholds for each camera.
- Review flagged clips privately and resume interrupted jobs from SQLite.

## Quick start

Follow the [CPU quickstart](./quickstart.md) to load the verified model.
Then [scan a generated clip](./getting-started.md) in an isolated archive.

!!! warning "A clean decision can be wrong"
    Review mode automatically publishes clips with no match. Keep the test
    archive private until you have [measured missed detections](./configuration.md#calibration-and-deletion-switch).

## Where to next

| Task | Guide |
| --- | --- |
| Plan storage and recorder ownership | [Architecture](./architecture.md) |
| Prepare an offline host | [Installation](./installation.md) |
| Switch one camera and roll back | [One-camera rollout](./deployment.md) |
| Check capacity and job status | [Benchmarks](./benchmark.md) and [CLI reference](./api.md) |
| Diagnose a failed scan | [Troubleshooting](./troubleshooting.md) |

## Support

Check the [FAQ](./faq.md) and [known limitations](./roadmap.md).
[Report an issue](https://github.com/willtheorangeguy/camera-nudity-detector/issues/new)
with synthetic examples. Remove camera URLs, filenames and ping tokens.
