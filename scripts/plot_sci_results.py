#!/usr/bin/env python3
"""Generate publication-quality plots for BLE SCI PPK2 power measurements."""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def load_summary(csv_path: Path) -> list[dict]:
    rows = []
    with open(csv_path, newline="") as f:
        for r in csv.DictReader(f):
            row = {}
            for k, v in r.items():
                if k in ("mode", "phy"):
                    row[k] = v
                elif k in ("interval_us", "fsu_us", "samples", "tx_ok", "tx_err", "avg_rtt_us"):
                    row[k] = int(v)
                else:
                    row[k] = float(v)
            rows.append(row)
    return rows


def load_waveform(csv_path: Path) -> tuple[np.ndarray, np.ndarray]:
    t_ms, i_uA = [], []
    with open(csv_path, newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            t_ms.append(float(row[0]))
            i_uA.append(float(row[1]))
    return np.asarray(t_ms), np.asarray(i_uA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dut", required=True, choices=["lm20", "l15"])
    ap.add_argument("--title", default=None)
    args = ap.parse_args()

    dut_label = args.title or ("nRF54LM20B DK (PCA10184)" if args.dut == "lm20" else "nRF54L15 DK (PCA10156)")
    root = Path(__file__).resolve().parent.parent
    csv_path = root / "results" / f"{args.dut}_sci_power_summary.csv"
    wf_dir = root / "results" / f"waveforms_{args.dut}"
    fig_dir = root / "docs" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    rows = load_summary(csv_path)
    idle = [r for r in rows if r["mode"] == "connected_idle"]
    active = [r for r in rows if r["mode"] == "connected_active_gatt"]
    sys_idle = next((r for r in rows if r["mode"] == "system_on_idle"), None)
    adv = next((r for r in rows if r["mode"] == "adv_100ms"), None)

    iv_ms = np.array([r["interval_us"] / 1000.0 for r in idle])
    idle_mA = np.array([r["avg_mA"] for r in idle])
    active_mA = np.array([r["avg_mA"] for r in active])
    idle_mW = np.array([r["avg_power_mW"] for r in idle])
    active_mW = np.array([r["avg_power_mW"] for r in active])

    plt.rcParams.update({
        "font.size": 10,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "figure.dpi": 160,
    })

    # --- Plot 1: Current & Power vs Connection Interval ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.0))
    fig.suptitle(f"{dut_label} — BLE SCI Real Power Consumption (VDD = 1.8 V, LE 2M, FSU = 60 µs)", fontsize=12, fontweight="bold")

    ax1.plot(iv_ms, idle_mA, "o-", linewidth=2.2, markersize=6, color="#1f77b4", label="Connected Idle (empty events)")
    ax1.plot(iv_ms, active_mA, "s-", linewidth=2.2, markersize=6, color="#d62728", label="Active GATT (20B Write-with-Resp)")
    ax1.axvline(7.5, color="#555555", linestyle="--", linewidth=1.2, label="Legacy BLE min (7.5 ms)")
    ax1.set_xscale("log")
    ax1.set_xticks(iv_ms)
    ax1.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax1.set_xlabel("Connection Interval (ms)")
    ax1.set_ylabel("Average Current (mA)")
    ax1.set_title("Average Current vs Connection Interval")
    ax1.legend(loc="upper right", fontsize=8.5)
    for x, y in zip(iv_ms, idle_mA):
        if x in (0.625, 0.75, 1.0, 2.0, 7.5, 30.0):
            ax1.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8, color="#1f77b4")
    for x, y in zip(iv_ms, active_mA):
        if x in (0.625, 0.75, 1.0, 2.0, 7.5, 30.0):
            ax1.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color="#d62728")

    ax2.plot(iv_ms, idle_mW, "o-", linewidth=2.2, markersize=6, color="#1f77b4", label="Connected Idle (mW)")
    ax2.plot(iv_ms, active_mW, "s-", linewidth=2.2, markersize=6, color="#d62728", label="Active GATT (mW)")
    ax2.axvline(7.5, color="#555555", linestyle="--", linewidth=1.2, label="Legacy BLE min (7.5 ms)")
    if adv:
        ax2.axhline(adv["avg_power_mW"], color="#2ca02c", linestyle=":", linewidth=1.4, label=f"Adv 100 ms ({adv['avg_power_mW']:.2f} mW)")
    ax2.set_xscale("log")
    ax2.set_xticks(iv_ms)
    ax2.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax2.set_xlabel("Connection Interval (ms)")
    ax2.set_ylabel("Average Power at 1.8 V (mW)")
    ax2.set_title("Average Power vs Connection Interval")
    ax2.legend(loc="upper right", fontsize=8.5)

    plt.tight_layout()
    fig.savefig(fig_dir / f"{args.dut}_sci_power_vs_interval.png", bbox_inches="tight")
    plt.close(fig)

    # --- Plot 2: Charge per Event & Active GATT RTT / Throughput ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.0))
    fig.suptitle(f"{dut_label} — Per-Event Energy Efficiency & GATT Latency", fontsize=12, fontweight="bold")

    idle_q = np.array([r["charge_per_event_uC"] for r in idle])
    active_q = np.array([r["charge_per_event_uC"] for r in active])
    idle_floor = np.array([r["sleep_floor_p10_uA"] for r in idle])

    ax1.plot(iv_ms, idle_q, "o-", linewidth=2.2, color="#1f77b4", label="Idle Charge/Event (µC)")
    ax1.plot(iv_ms, active_q, "s-", linewidth=2.2, color="#d62728", label="Active GATT Charge/Event (µC)")
    ax1.axvline(7.5, color="#555555", linestyle="--", linewidth=1.1)
    ax1.set_xscale("log")
    ax1.set_xticks(iv_ms)
    ax1.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax1.set_xlabel("Connection Interval (ms)")
    ax1.set_ylabel("Total Charge per Connection Event (µC)")
    ax1.set_title("Charge per Event & Inter-Event Sleep Floor")

    ax1_r = ax1.twinx()
    ax1_r.plot(iv_ms, idle_floor, "^--", linewidth=1.5, color="#ff7f0e", alpha=0.85, label="Idle Sleep Floor p10 (µA)")
    ax1_r.set_ylabel("Sleep Floor p10 (µA)", color="#ff7f0e")
    ax1_r.tick_params(axis="y", labelcolor="#ff7f0e")
    ax1_r.grid(False)

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1_r.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8)

    rtt_ms = np.array([r["avg_rtt_us"] / 1000.0 for r in active])
    pps = np.array([r["pkt_per_s"] for r in active])

    ax2.plot(iv_ms, rtt_ms, "o-", linewidth=2.2, color="#9467bd", label="GATT Write-Resp RTT (ms)")
    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xticks(iv_ms)
    ax2.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax2.set_xlabel("Connection Interval (ms)")
    ax2.set_ylabel("Mean Round-Trip Time (ms)", color="#9467bd")
    ax2.tick_params(axis="y", labelcolor="#9467bd")
    ax2.set_title("Active GATT Latency (RTT) & Packet Rate")

    ax2_r = ax2.twinx()
    ax2_r.plot(iv_ms, pps, "s--", linewidth=2.0, color="#2ca02c", label="GATT Rate (pkt/s)")
    ax2_r.set_ylabel("Throughput (pkt/s)", color="#2ca02c")
    ax2_r.tick_params(axis="y", labelcolor="#2ca02c")
    ax2_r.grid(False)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="center right", fontsize=8.5)

    plt.tight_layout()
    fig.savefig(fig_dir / f"{args.dut}_sci_charge_and_latency.png", bbox_inches="tight")
    plt.close(fig)

    # --- Plot 3: 100 kSPS PPK2 Waveforms ---
    fig, axes = plt.subplots(2, 2, figsize=(13.0, 7.2))
    fig.suptitle(f"{dut_label} — Real 100 kSPS PPK2 Current Waveforms (VDD = 1.8 V)", fontsize=12, fontweight="bold")

    panels = [
        ("idle_625us", "Connected Idle — 625 µs (1600 Hz)", 6.0, "#1f77b4"),
        ("idle_1000us", "Connected Idle — 1.0 ms (1000 Hz)", 8.0, "#1f77b4"),
        ("idle_7500us", "Connected Idle — 7.5 ms Legacy BLE Min", 30.0, "#2ca02c"),
        ("active_750us", "Active GATT (20B WWR) — 750 µs (680 pkt/s)", 6.0, "#d62728"),
    ]

    for ax, (name, title, tmax, color) in zip(axes.flat, panels):
        p = wf_dir / f"{name}.csv"
        if not p.exists():
            continue
        t, i_uA = load_waveform(p)
        mask = t <= tmax
        ax.plot(t[mask], i_uA[mask] / 1000.0, linewidth=0.9, color=color)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.set_xlabel("Time (ms)")
        ax.set_ylabel("Current (mA)")
        ax.set_ylim(-0.3, 13.0)

    plt.tight_layout()
    fig.savefig(fig_dir / f"{args.dut}_sci_waveforms.png", bbox_inches="tight")
    plt.close(fig)

    print(f"Generated 3 plots in {fig_dir}")


if __name__ == "__main__":
    main()
