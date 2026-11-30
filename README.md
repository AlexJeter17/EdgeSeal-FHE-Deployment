# EdgeSeal-FHE-Deployment

Real-hardware validation of EdgeSeal-FHE, completed as a Master of Science project in Computer Science at
California State University, Dominguez Hills (Fall 2026).

**EdgeSeal-FHE** (Jeter, Pankey-Thompson, Rahimi Moosavi, Jalooli, *Procedia Computer Science* 280 (2026) 363–370,
[PDF](docs/EdgeSeal-FHE_Procedia2026.pdf)) applies CKKS fully homomorphic encryption (TenSEAL) at the edge, so
physiological IoT data never exists in plaintext beyond the wearable-to-edge boundary. The paper's edge and network
results came from **simulation**: device speed was a scaling factor applied to desktop timings, and the network was a
fixed 50 Mbps / 20 ms model.

**This project** runs the same pipeline on a real **Raspberry Pi 400** (BCM2711, 4 GB, 1.8 GHz, passive cooling) that
sends CKKS ciphertext over HTTPS and wired Ethernet to an ingest service on **Google Cloud Run** (us-west2), provisioned
with Terraform. Each measured value is compared with its simulated counterpart against a **±20%** convergence band
that was fixed before any measurement.

## Results

Full run on 2026-11-28: 50 local trials per configuration, 200 warm requests per data type, 3 cold starts. Values are
means for the 300-dimensional embedding at N = 8192. Throughput uses the paper's formula (1000 / mean end-to-end); from
the device-view latency it is 20.47 /s (+68%).

| Metric | Simulated (paper) | Measured | Difference | Within ±20% |
|---|---|---|---|---|
| Encryption | 6.90 ms | 16.61 ms | +141% | No |
| Ciphertext size | 326.4 KB | 323.6 KB | -1% | Yes |
| Decryption MSE | 1.41e-18 | 1.594e-18 | +13% | Yes |
| One-way network latency | 75.12 ms | 10.50 ms | -86% | No |
| End-to-end latency | 82.02 ms | 27.21 ms | -67% | No |
| Throughput | 12.19 /s | 36.7 /s | +201% | No |
| Encryption, mean of 4 data types | 7.24 ms | 16.64 ms | +130% | No |
| End-to-end, mean of 4 data types | 81.12 ms | 27.13 ms | -67% | No |
| Real-time threshold | < 100 ms | 27.21 ms (48.86 ms device view) | | Pass |

**What this shows**

- **Quantities fixed by the algorithm carried over; quantities that depend on hardware or the network did not.**
  Ciphertext size and decryption error match the paper. Every timing metric falls outside the band.
- **The errors go in opposite directions.** The simulation's 0.5 performance scale underestimates the Pi's encryption
  cost (the Pi is 3.7x slower than the paper's desktop, not 2x), and on this wired path to a nearby cloud region its
  50 Mbps link overestimates network delay.
  The two partly cancel in the end-to-end total.
- **The network no longer dominates on a wired path.** It is about 92% of end-to-end latency in the simulation and
  roughly half when measured (39% to 51% depending on the one-way estimate), so edge computation and the network now
  cost about the same. A phone on Wi-Fi or cellular would likely see a smaller gap.
- **Real-time holds in steady state.** Every one of 800 warm trials finished under 100 ms by the paper's definition,
  and 99.6% did when serialization and the full round trip are included.
- **Costs the simulation leaves out:** a new HTTPS connection adds about 125 ms (93 ms of it is the Pi loading its
  TLS certificate bundle, only 28 ms is the handshake), and a Cloud Run cold start takes about 2 seconds.
- **Library version ruled out.** The paper's TenSEAL 0.3.14 cannot be installed on the Pi, so the Pi uses 0.3.18. A
  desktop control showed 0.3.18 is about 13% faster than 0.3.14, so the version does not explain the Pi's slower
  encryption.

Full comparison: [`benchmarks/results/20261128-092740-full/comparison.md`](benchmarks/results/20261128-092740-full/comparison.md).
Run conditions, desktop control, and all twelve deployment findings: [`docs/setup-record.md`](docs/setup-record.md).

## Repository layout

```
original/     Frozen copy of the paper's code and raw simulation results (reference only)
edge/         Raspberry Pi side: pinned OS image record, build script, hash-pinned requirements, smoke tests
cloud/        FastAPI ingest service and its container (receives ciphertext, returns an ACK, stores nothing)
infra/        Terraform for Google Cloud: billing budget, Artifact Registry, Cloud Run
benchmarks/   Reference values traced to the paper's code, measurement harness, comparison script, results
docs/         The published paper and the setup record (deployed configuration, runs, findings)
```

## Reproducing the results

1. **Edge:** flash the OS release in [`edge/OS_IMAGE.md`](edge/OS_IMAGE.md), then follow [`edge/README.md`](edge/README.md)
   to run `edge/build.sh` and the smoke tests.
2. **Cloud:** follow [`infra/terraform/README.md`](infra/terraform/README.md). Every stage is planned, reviewed, then
   applied, starting with the billing budget.
3. **Benchmark:** on the Pi, set `EDGESEAL_URL` to the service URL and run
   ```
   python benchmarks/run_pilot.py --image-digest <deployed digest>
   python benchmarks/run_benchmark.py --label full --phases local,conn,net,cold \
       --local-trials 50 --conn-trials 30 --net-trials 200 --cold-starts 3 --image-digest <deployed digest>
   ```
4. **Compare:** `python benchmarks/compare.py benchmarks/results/raw/<run directory>`
   (add `--control "<glob of desktop control runs>"` to include the TenSEAL control).

Details on the harness, metric definitions, and measurement rules are in [`benchmarks/README.md`](benchmarks/README.md).

## Status

| Component | Status |
|---|---|
| Original code imported, paper numbers traced to their source | ✅ |
| Cloud ingest service + Terraform (Cloud Run, us-west2) | ✅ |
| Raspberry Pi 400 setup and edge build | ✅ |
| Pilot, full benchmark, desktop TenSEAL control | ✅ 2026-11-28 |
| Simulated-vs-measured comparison | ✅ |
| Cloud teardown (free trial ends 2026-12-31) | ⏳ |
| Homomorphic analytics in the cloud (scoring, aggregation, thresholds) | Future work |

## Data policy

Only **synthetic** physiological data is used, generated with the original code's own generators. No real patient
data is ever added to this repository.

## License

[MIT](LICENSE)
