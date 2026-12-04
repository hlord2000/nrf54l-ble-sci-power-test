#!/usr/bin/env python3
"""Generate 1.8 V vs 3.3 V comparison plot for nRF54LM20B DK BLE SCI sweep."""

import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np


def load_summary(path: Path) -> list[dict]:
    rows = []
    with open(path, newline="") as f:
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


def main():
    root = Path(__file__).resolve().parent.parent
    r18 = load_summary(root / "results" / "lm20_sci_power_summary.csv")
    r33 = load_summary(root / "results" / "lm20_3v3_sci_power_summary.csv")

    idle18 = [r for r in r18 if r["mode"] == "connected_idle"]
    idle33 = [r for r in r33 if r["mode"] == "connected_idle"]
    act18 = [r for r in r18 if r["mode"] == "connected_active_gatt"]
    act33 = [r for r in r33 if r["mode"] == "connected_active_gatt"]

    iv_ms = np.array([r["interval_us"] / 1000.0 for r in idle18])

    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 160})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.2))
    fig.suptitle("nRF54LM20B DK (DCDC) — 1.8 V vs 3.3 V BLE SCI Comparison (LE 2M, FSU = 60 µs)", fontsize=12, fontweight="bold")

    # Left: Average Current (mA)
    ax1.plot(iv_ms, [r["avg_mA"] for r in idle18], "o-", color="#1f77b4", linewidth=2.0, label="Idle @ 1.8 V")
    ax1.plot(iv_ms, [r["avg_mA"] for r in idle33], "o--", color="#17becf", linewidth=2.0, label="Idle @ 3.3 V")
    ax1.plot(iv_ms, [r["avg_mA"] for r in act18], "s-", color="#d62728", linewidth=2.0, label="Active GATT @ 1.8 V")
    ax1.plot(iv_ms, [r["avg_mA"] for r in act33], "s--", color="#ff7f0e", linewidth=2.0, label="Active GATT @ 3.3 V")
    ax1.axvline(7.5, color="#555555", linestyle=":", linewidth=1.2, label="Legacy BLE min (7.5 ms)")
    ax1.set_xscale("log")
    ax1.set_xticks(iv_ms)
    ax1.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax1.set_xlabel("Connection Interval (ms)")
    ax1.set_ylabel("Average Current (mA)")
    ax1.set_title("Average Current: 3.3 V draws ~35–46% less mA (DCDC)")
    ax1.legend(loc="upper right", fontsize=8.5)

    # Right: Average Power (mW)
    ax2.plot(iv_ms, [r["avg_power_mW"] for r in idle18], "o-", color="#1f77b4", linewidth=2.0, label="Idle @ 1.8 V")
    ax2.plot(iv_ms, [r["avg_power_mW"] for r in idle33], "o--", color="#17becf", linewidth=2.0, label="Idle @ 3.3 V")
    ax2.plot(iv_ms, [r["avg_power_mW"] for r in act18], "s-", color="#d62728", linewidth=2.0, label="Active GATT @ 1.8 V")
    ax2.plot(iv_ms, [r["avg_power_mW"] for r in act33], "s--", color="#ff7f0e", linewidth=2.0, label="Active GATT @ 3.3 V")
    ax2.axvline(7.5, color="#555555", linestyle=":", linewidth=1.2, label="Legacy BLE min (7.5 ms)")
    ax2.set_xscale("log")
    ax2.set_xticks(iv_ms)
    ax2.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax2.set_xlabel("Connection Interval (ms)")
    ax2.set_ylabel("Average Power (mW)")
    ax2.set_title("Average Power: 1.8 V is ~13–20% lower mW (higher buck eff.)")
    ax2.legend(loc="upper right", fontsize=8.5)

    plt.tight_layout()
    out = root / "docs" / "figures" / "lm20_1v8_vs_3v3_comparison.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out)


if __name__ == "__main__":
    main()
