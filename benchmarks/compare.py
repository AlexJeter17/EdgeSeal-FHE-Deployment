"""Compare a measured run against the paper's reference values.

Reads `summary.csv` (and the per-trial CSVs) from a run directory written by `run_benchmark.py`,
matches each measured metric to its row in `reference_values.csv`, and reports the relative
difference with a convergence verdict:

    within  |difference| <= 20 %   (the study's convergence band)
    above   measured more than 20 % above the paper value
    below   measured more than 20 % below the paper value
    pass / fail   for criteria rows (the 100 ms real-time threshold)
    not compared  no faithful measured equivalent (reason given)

Optionally summarizes desktop control runs (TenSEAL version control) given with --control.

Writes, into --out (default benchmarks/results/<run dir name>/):
    comparison.csv   one row per reference value
    comparison.md    the same table in Markdown
    conn_by_kind.csv connection-setup phase split by client kind (stdlib vs requests)
    control.csv      desktop control summary (only with --control)
    summary.csv      copy of the run's summary.csv
The run's run.json is not copied because it holds the service URL.

Standard library only, so it runs on the Pi or the desktop without the edge venv.

Usage:
    python benchmarks/compare.py benchmarks/results/raw/<run dir> \
        [--control "benchmarks/results/raw/*-desk-*"]
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import shutil
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BAND = 0.20
DATA_TYPES = ["embedding300", "vitals3", "ecg300", "ecg500"]


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(s: str) -> float | None:
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


class Summary:
    """Lookup over summary.csv rows by (metric, poly_degree, data_type)."""

    def __init__(self, rows: list[dict]):
        self.rows = rows

    def get(self, metric: str, n: str = "", dt: str = "", field: str = "mean") -> float:
        hits = [r for r in self.rows
                if r["metric"] == metric and r["poly_degree"] == n and r["data_type"] == dt]
        if len(hits) != 1:
            raise KeyError(f"{metric} N={n!r} {dt!r}: {len(hits)} rows")
        return float(hits[0][field])


def verdict(measured: float, ref: float) -> tuple[float, str]:
    diff = (measured - ref) / ref
    if abs(diff) <= BAND:
        return diff, "within"
    return diff, "above" if diff > 0 else "below"


def build_rows(run: Path, refs: dict[str, dict]) -> list[dict]:
    s = Summary(read_csv(run / "summary.csv"))
    net = [r for r in read_csv(run / "net.csv") if r["warmup"] == "False"]
    out: list[dict] = []

    def add(ref_id: str, measured: float | None, measured_def: str, *, note: str = "",
            status: str | None = None, unit_scale: float = 1.0):
        ref = refs[ref_id]
        ref_val = float(ref["paper_value"])
        row = {
            "metric_id": ref_id,
            "paper_value": ref["paper_value"],
            "unit": ref["unit"],
            "paper_definition": ref["definition_in_original_code"],
            "measured_value": "",
            "measured_definition": measured_def,
            "difference_pct": "",
            "verdict": status or "",
            "note": note,
        }
        if measured is not None and status is None:
            m = measured * unit_scale
            diff, v = verdict(m, ref_val)
            row["measured_value"] = f"{m:.4g}"
            row["difference_pct"] = f"{diff * 100:+.1f}"
            row["verdict"] = v
        elif measured is not None:
            row["measured_value"] = f"{measured * unit_scale:.4g}"
        out.append(row)

    emb = "embedding300"
    enc8 = s.get("local_enc_ms", "8192", emb)

    add("enc_latency_lowend_embedding", enc8,
        "Pi mean ts.ckks_vector time, N=8192, 300-dim embedding, n=50",
        note="Primary test of the simulation's 50% CPU-scale model.")
    add("enc_latency_lowend_avg4",
        statistics.mean(s.get("local_enc_ms", "8192", d) for d in DATA_TYPES),
        "mean over the 4 data types of Pi mean encryption time, N=8192")
    add("enc_latency_desktop_n8192", enc8,
        "Pi mean encryption, N=8192 (same metric as the desktop value)",
        note="Desktop-to-Pi gap, not a test of the simulation.")
    add("enc_latency_desktop_n16384", s.get("local_enc_ms", "16384", emb),
        "Pi mean encryption, N=16384", note="Desktop-to-Pi gap, not a test of the simulation.")
    add("throughput_enc_single_thread_desktop", s.get("local_enc_throughput_1thread", "8192", emb),
        "Pi encryption-only throughput, 1 thread, N=8192",
        note="Desktop-to-Pi gap, not a test of the simulation.")
    add("ciphertext_size_n8192", s.get("local_ct_bytes", "8192", emb),
        "Pi mean serialized size / 1024, N=8192, n=50", unit_scale=1 / 1024,
        note="Size varies by a few hundred bytes per encryption (Finding 10).")
    add("mse_n4096", s.get("local_mse", "4096", emb), "Pi mean MSE, N=4096")
    add("mse_n8192", s.get("local_mse", "8192", emb), "Pi mean MSE, N=8192")
    add("mse_n16384", s.get("local_mse", "16384", emb), "Pi mean MSE, N=16384")

    add("network_lowend_embedding", s.get("net_oneway_rtt_half_ms", "", emb),
        "(RTT - server handling) / 2, warm HTTPS session, Pi to Cloud Run, n=200",
        note="Primary one-way estimate.")
    oneway_clock = s.get("net_oneway_clock_ms", "", emb)
    ref = refs["network_lowend_embedding"]
    d, v = verdict(oneway_clock, float(ref["paper_value"]))
    out.append({
        "metric_id": "network_lowend_embedding (clock)",
        "paper_value": ref["paper_value"], "unit": ref["unit"],
        "paper_definition": ref["definition_in_original_code"],
        "measured_value": f"{oneway_clock:.4g}",
        "measured_definition": "server_recv_ns - client_send_wall_ns (chrony-synced clocks), n=200",
        "difference_pct": f"{d * 100:+.1f}", "verdict": v,
        "note": "Secondary one-way estimate; includes clock offset error and server receive time.",
    })

    e2e_pd = s.get("e2e_paper_def_ms", "", emb)
    add("e2e_lowend_embedding", e2e_pd,
        "encryption + (RTT - handling)/2 per trial, mean, n=200 (paper definition)")
    add("e2e_lowend_avg4",
        statistics.mean(s.get("e2e_paper_def_ms", "", d) for d in DATA_TYPES),
        "mean over the 4 data types of the paper-definition end-to-end mean")

    add("throughput_lowend_embedding", 1000.0 / e2e_pd,
        "1000 / mean(paper-definition end-to-end) (paper definition)",
        note="Definition match; no serialization, half the round trip.")
    ref = refs["throughput_lowend_embedding"]
    thr = s.get("throughput_sequential", "", emb)
    d, v = verdict(thr, float(ref["paper_value"]))
    out.append({
        "metric_id": "throughput_lowend_embedding (measured)",
        "paper_value": ref["paper_value"], "unit": ref["unit"],
        "paper_definition": ref["definition_in_original_code"],
        "measured_value": f"{thr:.4g}",
        "measured_definition": "samples per second over the 200 sequential encrypt+serialize+POST trials",
        "difference_pct": f"{d * 100:+.1f}", "verdict": v,
        "note": "What the device achieves sequentially, including serialization and the full round trip.",
    })

    # Real-time criterion: device-view end-to-end per trial (encrypt + serialize + RTT).
    e2e_rtt = [float(r["enc_ms"]) + float(r["ser_ms"]) + float(r["rtt_ms"]) for r in net]
    under = sum(x < 100 for x in e2e_rtt) / len(e2e_rtt)
    mean_rtt = statistics.mean(e2e_rtt)
    add("realtime_threshold", mean_rtt,
        "device-view end-to-end (enc + ser + RTT), mean over all 4 data types, n=800",
        status="pass" if mean_rtt < 100 else "fail",
        note=f"{under * 100:.1f}% of warm trials under 100 ms; max {max(e2e_rtt):.1f} ms. "
             f"Cold start excluded (see cold.csv).")

    add("e2e_local_pipeline_desktop", None, "", status="not compared",
        note="Needs the FastText embedding and autoencoder stages, not ported to the Pi. "
             f"Pi crypto stages alone (enc+ser+deser+dec, N=8192): "
             f"{enc8 + s.get('local_ser_ms', '8192', emb) + s.get('local_deser_ms', '8192', emb) + s.get('local_dec_ms', '8192', emb):.1f} ms.")
    add("throughput_table1", None, "", status="not compared",
        note="Definition unverified in the original code.")
    add("cpu_cycles_lowend_embedding", None, "", status="not compared",
        note="Needs perf counters; not measured.")
    for rid in ("reconstruction_fidelity_avg3", "reconstruction_fidelity_n8192"):
        add(rid, None, "", status="not compared",
            note="Quality-% formula not in the original code; MSE is compared instead.")
    return out


def conn_by_kind(run: Path) -> list[dict]:
    rows = read_csv(run / "conn.csv")
    cols = ["sslctx_system_ms", "sslctx_certifi_ms", "dns_ms", "tcp_ms", "tls_ms",
            "first_get_ms", "second_get_ms"]
    out = []
    for kind in sorted({r["kind"] for r in rows}):
        for c in cols:
            vals = [v for r in rows if r["kind"] == kind and (v := fnum(r[c])) is not None]
            if not vals:
                continue
            out.append({"kind": kind, "metric": c, "n": len(vals),
                        "mean": f"{statistics.mean(vals):.4g}",
                        "median": f"{statistics.median(vals):.4g}",
                        "min": f"{min(vals):.4g}", "max": f"{max(vals):.4g}"})
    return out


def control(pattern: str) -> list[dict]:
    """Desktop control: group run dirs by label, average the per-run means and medians."""
    groups: dict[str, list[Path]] = defaultdict(list)
    for d in sorted(glob.glob(pattern)):
        p = Path(d)
        meta = json.loads((p / "run.json").read_text(encoding="utf-8"))
        groups[meta["label"]].append(p)
    out = []
    for label, dirs in groups.items():
        meta = json.loads((dirs[0] / "run.json").read_text(encoding="utf-8"))
        per: dict[tuple, list[float]] = defaultdict(list)
        for p in dirs:
            s = Summary(read_csv(p / "summary.csv"))
            for key in [("local_enc_ms", "4096"), ("local_enc_ms", "8192"), ("local_enc_ms", "16384"),
                        ("local_ser_ms", "8192"), ("local_ct_bytes", "8192"), ("local_mse", "8192"),
                        ("local_enc_throughput_1thread", "8192")]:
                per[key + ("median",)].append(s.get(key[0], key[1], "embedding300", "median"))
                per[key + ("mean",)].append(s.get(key[0], key[1], "embedding300", "mean"))
        row = {"label": label, "python": meta["python"],
               "tenseal": meta["packages"].get("tenseal", ""), "runs": len(dirs)}
        for (m, n, f), vals in per.items():
            row[f"{m}_N{n}_{f}"] = f"{statistics.mean(vals):.4g}"
        out.append(row)
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def to_md(rows: list[dict]) -> str:
    head = "| Metric | Paper | Measured | Unit | Difference | Verdict |\n|---|---|---|---|---|---|\n"
    body = "".join(
        f"| {r['metric_id']} | {r['paper_value']} | {r['measured_value'] or '-'} | {r['unit']} | "
        f"{(r['difference_pct'] + ' %') if r['difference_pct'] else '-'} | {r['verdict']} |\n"
        for r in rows)
    return head + body


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", type=Path, help="run directory written by run_benchmark.py")
    ap.add_argument("--refs", type=Path, default=HERE / "reference_values.csv")
    ap.add_argument("--control", default="", help="glob of desktop control run directories")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    refs = {r["metric_id"]: r for r in read_csv(args.refs)}
    rows = build_rows(args.run, refs)
    out = args.out or HERE / "results" / args.run.name
    out.mkdir(parents=True, exist_ok=True)

    write_csv(out / "comparison.csv", rows)
    md = to_md(rows)
    (out / "comparison.md").write_text(
        f"# Comparison: `{args.run.name}` vs paper (band +/-{BAND * 100:.0f}%)\n\n" + md
        + "\n" + "\n".join(f"- **{r['metric_id']}**: {r['note']}" for r in rows if r["note"]) + "\n",
        encoding="utf-8")
    write_csv(out / "conn_by_kind.csv", conn_by_kind(args.run))
    shutil.copy(args.run / "summary.csv", out / "summary.csv")
    if args.control:
        write_csv(out / "control.csv", control(args.control))

    print(md)
    print(f"written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
