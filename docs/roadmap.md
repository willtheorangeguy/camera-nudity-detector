# Known limitations

These are current boundaries of the implementation. There is no release
schedule for removing them.

- **Remote inference.** The worker owns local storage and runs the detector
  in process. The [separate GPU host design](./architecture.md#separate-gpu-host)
  requires an adapter that has not been implemented.
- **Sampling.** At 4 fps, events between samples can be missed. Resizing
  a wide view to 320 pixels can hide distant subjects. Measure errors by
  camera and lighting condition before considering automatic deletion.
- **Recorder integration.** The handoff uses Linux `/proc`, GNU timestamps
  and a single trusted writer. It does not recover interrupted incoming
  segments automatically.
- **Capacity.** Local benchmarks cover a Ryzen 5 9600X and RTX 3090 Ti.
  Verify Pascal support, host storage throughput and live RTSP timing on
  the deployment host before relying on those results.
- **Retention.** Archive cleanup does not manage quarantine, interrupted
  recordings or ledger growth. Monitor their storage separately.
