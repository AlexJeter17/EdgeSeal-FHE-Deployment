# Setup record

What was actually deployed, and every problem hit along the way. Deployment friction is a thesis finding,
so each one records what happened, the evidence, and the workaround. Append new findings at the end;
don't renumber.

## Edge device (Raspberry Pi 400)

| Item | Value |
|---|---|
| Board | Raspberry Pi 400 Rev 1.0 (BCM2711, 4 GB, 1.8 GHz stock). Not a Pi 4. |
| OS image | Raspberry Pi OS (Legacy, 64-bit), Debian 12 Bookworm, release 2026-10-06. Pinned in [`edge/OS_IMAGE.md`](../edge/OS_IMAGE.md). |
| Kernel | `6.12.115+rpt-rpi-v8 #1 SMP PREEMPT Debian 1:6.12.115-1+rpt1 (2026-11-03) aarch64` |
| Userland | 64-bit (`getconf LONG_BIT` = 64, `dpkg --print-architecture` = arm64) |
| Firmware / bootloader | Firmware Sep 14 2026 (a869839...). EEPROM 2026-09-23, up to date. |
| Python | 3.11.2 (system). pip blocks system-wide installs (PEP 668), so everything goes in a venv. |
| Toolchain | gcc 12.2.0, cmake 3.25.1, git 2.39.5, build-essential 12.9, libopenblas-dev 0.3.21, python3-dev / python3-venv 3.11.2 |
| RAM / swap | 3.7 GiB usable. Swap 4.0 GiB via dphys-swapfile (`/var/swap`, `CONF_SWAPSIZE=4096`, `CONF_MAXSWAP=4096`). |
| Disk | 16 GB microSD: 15G root, 8.9G used, about 4.5G free at setup. |
| Boot target | Console (`multi-user.target`). Desktop off for benchmark runs. |
| CPU governor | Default `ondemand` (600 to 1800 MHz). Set to `performance` per benchmark run, logged, restored after. Not persistent. |
| Thermal | Passive heatsink, no fan. Idle 32.6 °C five minutes after boot, `get_throttled` = `0x0`. Ambient about 69 °F (estimated). |
| Power | PSU that came with the Pi 400 kit (presumed official; label not checked). |
| Clock | chrony 4.3 (systemd-timesyncd removed), Debian NTP pool, stratum 3, RMS offset about 0.2 ms after settling. No RTC. |
| Network | Ethernet only (`eth0`), 192.168.50.65 reserved on the router. No Wi-Fi profile configured. |
| Access | `ssh -4 <user>@192.168.50.65` (ed25519 key with passphrase). `-4` is required on Windows, see Finding 4. |
| Setup logs | `~/setup-logs/` on the Pi (apt logs, original dphys-swapfile config, final-state snapshot) |

## Cloud (Google Cloud)

| Item | Value |
|---|---|
| Project | `masters-project-csudh-2026` (number 51281970519) |
| Billing | Free trial ($300 credit), ends 2026-12-31. Not upgraded; testing finishes before then. |
| Budget | $15/month, project-scoped, `EXCLUDE_ALL_CREDITS`, alerts at 50/90/100% |
| Kill switch | None. A free-trial account cannot be charged; see [`infra/terraform/README.md`](../infra/terraform/README.md). |
| Terraform | 1.17.2 (checksum-verified, in `~/bin` in Cloud Shell), google provider 8.11.0. State lives only in Cloud Shell. |
| Artifact Registry | `us-west2-docker.pkg.dev/masters-project-csudh-2026/edgeseal` (immutable tags) |
| Base image | `python:3.11-slim@sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535` |
| Cloud Run | `edgeseal-ingest`, us-west2, 1 vCPU / 512Mi, min 0 / max 2 instances, `cpu_idle = true`, `startup_cpu_boost = false`, public, runtime service account with no roles |

### Image deployments

| Date | Git commit (image tag) | Digest | Notes |
|---|---|---|---|
| 2026-11 | `dbea37ea22936802ac2f618f15fbad7a2c1612c3` | `sha256:26e325f1f8acaa7f7dd04041078fc0e21526720b5d7a053b4e93fecffed74e78` | First deploy (ingest-only) |
| 2026-11-13 | `84469dca5eff28a11bcb681bfe2dba433c104430` | `sha256:2bf5cf774cda9df22a6f5d48078224fe7f1e6866b519bab58640f512b6c72ca4` | Adds `/health`. Smoke test from the Pi: `/health` HTTP 200 `{"ok":true}`; 1 KiB `/ingest` ACK `bytes: 1024`, server handling 72 µs, new instance with `cold_start: true` (expected for a new revision). |

## Edge build (2026-11-13)

Run of `edge/build.sh` at commit `e02559b` (branch `edge-build`). Full log on the Pi:
`~/setup-logs/edge-build-20261113-152907.log`, freeze in `~/setup-logs/edge-pip-freeze-20261113-152907.txt`.

| Item | Value |
|---|---|
| Method | Prebuilt, hash-pinned aarch64 cp311 wheels into `~/edgeseal-venv`; no compiling (Finding 9) |
| Build duration | 85 s (venv + download + install) |
| Installed | tenseal 0.3.18, numpy 1.26.4, torch 2.2.2, requests 2.34.2, certifi 2026.10.23, charset-normalizer 3.5.2, filelock 4.2.10, fsspec 2026.9.0, idna 3.20, Jinja2 3.1.6, MarkupSafe 3.0.4, mpmath 1.3.0, networkx 3.6.1, sympy 1.14.0, typing_extensions 4.16.0, urllib3 2.8.0 (venv base: pip 23.0.1, setuptools 66.1.1) |
| Disk | 4.5G free before, 3.9G after (about 0.6 GB used) |
| Memory | Swap unused during build |
| Thermal / power | 35.5 °C before, 38.4 °C after; `get_throttled` 0x0 before and after |
| Governor | `ondemand` (not changed; the build is not a benchmark) |
| Smoke test | context + Galois keys 647.1 ms; single encryption 17.81 ms (one cold run, not a benchmark); serialized N=8192 ciphertext 330,719 bytes (323.0 KB); MSE 1.596e-18; torch 4 threads OK |

## End-to-end smoke test (2026-11-13)

`edge/src/e2e_smoke.py` at commit `e213f69`, run on the Pi (Ethernet, `ondemand` governor) against image `84469dc`.
One `requests.Session`; `/health` opened the connection, then two POSTs of the same ciphertext.

| Check | Result |
|---|---|
| Serialized ciphertext (N=8192, 300-dim) | 330,954 bytes (323.2 KB) |
| `/health` | HTTP 200 `{"ok":true}` |
| POST 1 | HTTP 200, ACK `bytes` 330,954 (match), client RTT 42.9 ms, server handling 2,505 µs, `cold_start` false |
| POST 2 | HTTP 200, ACK `bytes` 330,954 (match), client RTT 46.5 ms, server handling 391 µs, `cold_start` false |
| Instance | Same instance for both (`473f2e83…`), already warmed by a desktop test run minutes earlier |

Result: **passed.** The full path (encrypt on the Pi, HTTPS to Cloud Run, server byte count) works. Timings are
orientation only (two samples, no warm-up, no governor control).

## Findings

1. **Preinstalled card was 32-bit.** The SD card that came with the kit ran Raspbian 11 Bullseye 32-bit
   (armhf, 2023-02-21, pi-gen f2d385517c96..., stage5) on a 64-bit kernel. `uname -m` reported `aarch64`.
   Only `getconf LONG_BIT` and `dpkg --print-architecture` showed the 32-bit userland.
   *Workaround:* reflashed with the pinned 64-bit image.
2. **Imager disables OS customisation for custom images.** Raspberry Pi Imager 2.0.12 turns off OS
   customisation (user, SSH) when a custom image file is selected. The independently downloaded and hashed
   file was therefore not used. The same release was flashed from Imager's built-in "Legacy, 64-bit" entry.
   Imager's own downloaded copy was not hashed; release identity was confirmed from `/etc/rpi-issue`.
3. **Imager Wi-Fi form blocked SSH settings.** In Imager 2.0.12, leaving Wi-Fi blank under "Secure network"
   blocked the SSH options. Choosing "Open network" with an empty SSID cleared it. No Wi-Fi profile was
   created (verified on the Pi).
4. **mDNS resolves to IPv6 link-local on Windows.** `edgeseal-pi.local` resolves to an IPv6 link-local
   address on Windows. *Workaround:* `ssh -4` to the reserved IPv4 address.
5. **Internet NTP accuracy.** chrony showed about 1 ms RMS offset right after install and about 0.2 ms after
   settling, with a multi-ms error bound. *Mitigation:* log `chronyc tracking` with every benchmark run.
6. **Cloud Shell no longer ships Terraform.** *Workaround:* installed a pinned, checksum-verified Terraform
   1.17.2 into `~/bin`.
7. **`docker push` to Artifact Registry failed from Cloud Shell.** Two attempts failed with TCP connection
   refused, against different Google IPs. `curl` from the same shell to the same IP worked (HTTP 401, as
   expected without auth). The Docker 29.9.3 daemon's network path is suspected.
   *Workaround:* `docker save` to a tarball, then `crane push` (crane v0.22.1 in `~/bin`).
8. **Cloud Run reserves `/healthz`.** Requests to `/healthz` get a Google 404 from the front end and never
   reach the container. *Workaround:* added a `/health` route (kept `/healthz` for local runs).
   *Resolved 2026-11-13:* `/health` returns HTTP 200 on Cloud Run (image `84469dc`).
9. **TenSEAL 0.3.14 (the paper's version) cannot be installed on the Pi as published.** PyPI has 0.3.14 wheels
   only for CPython 3.7 to 3.10 on x86_64/macOS/Windows, and no source distribution. Bookworm ships Python 3.11
   on aarch64. Building v0.3.14 from git would use its pinned pybind11 2.6.2, which predates Python 3.11 support,
   so it would likely need patching.
   *Decision (2026-11-13):* use the prebuilt TenSEAL 0.3.18 aarch64 cp311 wheel (bundles SEAL 4.3.3 instead of
   4.1.1). To separate the version effect from the hardware effect, the desktop encryption benchmark is re-run
   with both 0.3.14 and 0.3.18. First desktop check with 0.3.18: serialized N=8192 ciphertext 331,038 bytes
   (323.3 KB, paper 326.4 KB), MSE 1.7e-18 (paper 1.41e-18).
   torch 2.2.2 and numpy 1.26.4 match the paper's desktop environment (Python 3.10 there, 3.11 on the Pi).
10. **Serialized ciphertext size is not fixed.** With identical parameters, the N=8192 ciphertext of a 300-dim
    vector serialized to 331,038 bytes on the desktop and 330,719 bytes on the Pi (TenSEAL 0.3.18). Likely cause:
    SEAL compresses serialized output, so size varies a little with the random encryption noise. The paper's
    326.4 KB is one sample. *Consequence:* report ciphertext size as a distribution over trials, not as a constant.

11. **FastText model does not fit on the Pi.** The original pipeline builds 300-dim embeddings with FastText
    `cc.en.300.bin` (about 7 GB loaded). The Pi has 3.7 GiB usable RAM.
    *Decision:* use the original code's synthetic generators (copied unchanged). Encryption cost depends on N and
    vector length, not values, so this does not change encryption timings. It does mean the paper's 35.48 ms local
    pipeline (which includes the embedding and autoencoder stages) is not reproduced stage for stage.
12. **Connection setup costs about 125 ms, and most of it is not the TLS handshake.** An early Pi test showed the
    first request on a new connection at about 150 ms against 12 to 20 ms for later requests; at that point the
    whole cost was attributed to the TLS handshake. On the Windows desktop, Python SSL context creation alone took
    230 to 320 ms.
    *Resolved 2026-11-28 (full run, `conn` phase, n=30):* on the Pi, the pieces are SSL context creation 93.1 ms
    with the certifi bundle that `requests` loads (118.8 ms with the system store), DNS 3.7 ms, TCP connect 3.2 ms,
    TLS 1.3 handshake 27.7 ms. A fresh `requests.Session` pays 124.7 ms (mean; median 122.6) more on its first GET
    than on its second. So about three quarters of the new-connection overhead is local CPU work (parsing the CA
    bundle), not network. *Consequence:* a device should create its SSL context once and keep the connection
    alive; the warm network phase does both, and connection setup is reported separately.

Minor: the first boot happened with Ethernet unplugged; the Pi connected automatically once the cable was plugged in.

## Pilot run (2026-11-28)

`benchmarks/run_pilot.py` at commit `8e06d82` on the Pi, image `84469dc`
(`sha256:2bf5cf77...c72ca4`). Raw output `benchmarks/results/raw/20261128-090924-pilot/` (desktop copy, gitignored).

| Item | Value |
|---|---|
| Trials | local 3 warm-up + 20; conn 10; net 5 warm-up + 30 per data type; cold 3 |
| Conditions | performance governor (restored to `ondemand`), 32.1 -> 35.5 °C, `get_throttled` 0x0 both ends, one Cloud Run instance |
| Local variance | encryption 95% CI at 20 trials under 1% of the mean for every configuration |
| Network variance | 95% CI at 20 trials was 4 to 15% of the mean. Trials needed for a CI within 5% of the mean: embedding300 RTT 121, clock one-way 167; ecg300 87 and 137; vitals3 and ecg500 12 to 22 |
| Decision | Full-run counts: local 50, conn 30, net 200 per data type, cold 3 (approved 2026-11-28) |

## Full run (2026-11-28)

`benchmarks/run_benchmark.py --label full --phases local,conn,net,cold --local-trials 50 --conn-trials 30
--net-trials 200 --cold-starts 3`, commit `8e06d82` (clean tree), image `84469dc`. Started 09:27:40, finished
10:17:43 PST. Raw output `benchmarks/results/raw/20261128-092740-full/` plus the console log; summary and
comparison committed in [`benchmarks/results/20261128-092740-full/`](../benchmarks/results/20261128-092740-full/).

| Item | Value |
|---|---|
| Conditions | performance governor during run (restored to `ondemand`), 31.6 -> 34.0 °C, `get_throttled` 0x0 both ends, 1.8 GHz before and after, load 0.12 before |
| Clock | chrony stratum 3, system time 0.0002 ms fast before and 0.055 ms slow after; RMS offset 0.20 / 0.48 ms |
| Phase durations | local 25.0 s, conn 49.2 s, net 41.0 s, cold 2,886.6 s |
| Warm network | one connection for all 820 requests (`connections_opened` = 1), one instance (`403429bd`), every ACK byte count matched |
| Instances seen | 4: the warm instance and one new instance per cold start |
| Seed | 3506567638 |

Headline values (300-dim embedding, N=8192, means): encryption 16.61 ms; serialized ciphertext 331,377 B
(323.6 KB; range 330,265 to 331,900); MSE 1.59e-18; warm RTT 22.48 ms (median 20.79, p95 28.6); one-way
10.50 ms (RTT half) / 17.49 ms (clock); end-to-end 27.21 ms (paper definition) / 48.86 ms (device view);
sequential throughput 20.47 samples/s; cold start 1,997 ms mean (1,805 to 2,317, server handling under 2.5 ms).
Full table with verdicts: `comparison.md` in the results folder.

Two labeling notes for anyone reading the raw output: in `conn.csv` each trial has a `stdlib` row (raw sockets)
and a `requests` row, so the console prints `conn_first_get_ms` and `conn_second_get_ms` twice (stdlib first);
`conn_by_kind.csv` splits them. The stdlib first GET of trial 0 took 2,558 ms, most likely an instance start
after the idle gap since the pilot; the median is 15.5 ms.

## Desktop TenSEAL control (2026-11-28)

Answers Finding 9. AMD Ryzen 7 5800X, 48 GB, Windows 11, `run_benchmark.py --phases local --local-trials 50
--no-governor`. On Windows no Python version has wheels for both versions (0.3.14 stops at cp310, 0.3.18 starts at
cp311), so 0.3.16, available for both, bridges the Python change. Four environments, each run twice in the order
A B C D D C B A. NumPy 1.26.4 everywhere. Raw output `benchmarks/results/raw/*-desk-*`; summary in
`benchmarks/results/20261128-092740-full/control.csv`.

| Environment | Encryption N=8192 (median) | N=4096 | N=16384 | Serialize N=8192 | Ciphertext N=8192 | MSE N=8192 |
|---|---|---|---|---|---|---|
| Python 3.10.11 + TenSEAL 0.3.14 | 3.69 ms | 1.43 ms | 10.15 ms | 2.43 ms | 334,350 B | 1.51e-18 |
| Python 3.10.11 + TenSEAL 0.3.16 | 3.27 ms | 1.25 ms | 9.36 ms | 2.32 ms | 334,350 B | 1.50e-18 |
| Python 3.11.9 + TenSEAL 0.3.16 | 3.14 ms | 1.23 ms | 9.27 ms | 1.87 ms | 334,340 B | 1.48e-18 |
| Python 3.11.9 + TenSEAL 0.3.18 | 3.22 ms | 1.29 ms | 9.75 ms | 1.46 ms | 331,540 B | 1.51e-18 |

Result: 0.3.18 encrypts about 13% **faster** than 0.3.14 on the same machine (Python version accounts for about
4%). Adjusting the Pi's 16.61 ms by that ratio gives an estimated 19 ms under 0.3.14, so the library version does
not explain the gap to the simulated 6.90 ms; if anything it narrows it. The 0.3.14 ciphertext (334,350 B =
326.5 KiB) reproduces the paper's 326.4 KB; 0.3.18 serializes about 0.8% smaller and faster. MSE is unchanged.
The x86 version ratio may not carry over exactly to ARM.
