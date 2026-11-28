# Comparison: `20261128-092740-full` vs paper (band +/-20%)

| Metric | Paper | Measured | Unit | Difference | Verdict |
|---|---|---|---|---|---|
| enc_latency_lowend_embedding | 6.90 | 16.61 | ms | +140.7 % | above |
| enc_latency_lowend_avg4 | 7.24 | 16.64 | ms | +129.8 % | above |
| enc_latency_desktop_n8192 | 4.52 | 16.61 | ms | +267.4 % | above |
| enc_latency_desktop_n16384 | 8.60 | 49.5 | ms | +475.6 % | above |
| throughput_enc_single_thread_desktop | 275.5 | 60.57 | vectors/s | -78.0 % | below |
| ciphertext_size_n8192 | 326.4 | 323.6 | KB | -0.9 % | within |
| mse_n4096 | 4.06e-19 | 3.699e-19 | MSE | -8.9 % | within |
| mse_n8192 | 1.41e-18 | 1.594e-18 | MSE | +13.0 % | within |
| mse_n16384 | 6.76e-18 | 6.021e-18 | MSE | -10.9 % | within |
| network_lowend_embedding | 75.12 | 10.5 | ms | -86.0 % | below |
| network_lowend_embedding (clock) | 75.12 | 17.49 | ms | -76.7 % | below |
| e2e_lowend_embedding | 82.02 | 27.21 | ms | -66.8 % | below |
| e2e_lowend_avg4 | 81.12 | 27.13 | ms | -66.6 % | below |
| throughput_lowend_embedding | 12.19 | 36.74 | samples/s | +201.4 % | above |
| throughput_lowend_embedding (measured) | 12.19 | 20.47 | samples/s | +67.9 % | above |
| realtime_threshold | 100 | 48.71 | ms | - | pass |
| e2e_local_pipeline_desktop | 35.48 | - | ms | - | not compared |
| throughput_table1 | 179 | - | samples/s | - | not compared |
| cpu_cycles_lowend_embedding | 41.4e6 | - | cycles | - | not compared |
| reconstruction_fidelity_avg3 | 99.72 | - | % | - | not compared |
| reconstruction_fidelity_n8192 | 99.86 | - | % | - | not compared |

- **enc_latency_lowend_embedding**: Primary test of the simulation's 50% CPU-scale model.
- **enc_latency_desktop_n8192**: Desktop-to-Pi gap, not a test of the simulation.
- **enc_latency_desktop_n16384**: Desktop-to-Pi gap, not a test of the simulation.
- **throughput_enc_single_thread_desktop**: Desktop-to-Pi gap, not a test of the simulation.
- **ciphertext_size_n8192**: Size varies by a few hundred bytes per encryption (Finding 10).
- **network_lowend_embedding**: Primary one-way estimate.
- **network_lowend_embedding (clock)**: Secondary one-way estimate; includes clock offset error and server receive time.
- **throughput_lowend_embedding**: Definition match; no serialization, half the round trip.
- **throughput_lowend_embedding (measured)**: What the device achieves sequentially, including serialization and the full round trip.
- **realtime_threshold**: 99.6% of warm trials under 100 ms; max 186.3 ms. Cold start excluded (see cold.csv).
- **e2e_local_pipeline_desktop**: Needs the FastText embedding and autoencoder stages, not ported to the Pi. Pi crypto stages alone (enc+ser+deser+dec, N=8192): 33.6 ms.
- **throughput_table1**: Definition unverified in the original code.
- **cpu_cycles_lowend_embedding**: Needs perf counters; not measured.
- **reconstruction_fidelity_avg3**: Quality-% formula not in the original code; MSE is compared instead.
- **reconstruction_fidelity_n8192**: Quality-% formula not in the original code; MSE is compared instead.
