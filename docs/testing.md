# Testing

Run the [development checks](./development.md) from the checkout root.
The tests use generated MKVs in temporary directories. Keep real camera
footage out of fixtures, logs and issue reports.

## Coverage

| Area | Expected behavior |
| --- | --- |
| Review and deletion | Injected detections quarantine or unlink only the matching fixture. |
| Decoder and inference | Truncation, inference exceptions and malformed scores leave clips private. |
| Recovery | A restart after linking or unlinking resumes the recorded action. |
| Path safety | Symlink, identity and collision checks protect unrelated files. |
| Linux integration | Open descriptors block handoff. A second filesystem exercises verified copies. |
| Model | The installed ONNX model processes a benign fixture through the real worker. |

## Focused checks

```bash
python -m unittest discover -s tests -v -k restart
python -m unittest discover -s tests -v -k real
```

Inspect skips. Install the model for the real inference case and run on
Linux with /proc and a separate /dev/shm mount for the platform cases.
A passing synthetic suite verifies mechanics. It cannot estimate false
deletes or misses on your cameras.
