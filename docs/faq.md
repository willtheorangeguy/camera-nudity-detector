# FAQ

## Does review mode keep every clip private?

Only until the scan completes. The worker publishes negative decisions
automatically. A false negative can reach SMB. Start with a private archive
and [calibrate](./configuration.md#calibration-and-deletion-switch) using copies.

## Can I run without a GPU or internet connection?

Yes. Prepare the [offline wheelhouse](./installation.md) and install the
model locally. The default CPU provider works without CUDA. Omit
`healthchecks` to disable network pings from the worker. The recorder
still needs access to its configured camera stream.

## Why does a clip from before midnight appear in yesterday's folder?

The recorder puts its local start time in the name. The worker uses that
date even after a later review. Normal retention still uses the file's
modification time. A late release may expire at the next cleanup.

## Does switching modes empty quarantine?

No. Quarantined jobs require an explicit action. The mode applies when a
scan makes its decision. Pending jobs with a committed action resume that
action even after a configuration change.

## Is the model covered by the MIT license?

The [MIT license](./license.md) covers the project code. The model ships
separately in the NudeNet wheel. Its metadata identifies AGPL-3.0.
Review the upstream terms before redistributing weights.
