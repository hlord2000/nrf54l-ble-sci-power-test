#!/usr/bin/env python3
"""Generate head-to-head nRF54LM20B vs nRF54L15 BLE SCI comparison plots at 1.8 V and 3.3 V."""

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
    res = root / "results"
    fig_dir = root / "docs" / "figures"

    lm20_18 = load_summary(res / "lm20_sci_power_summary.csv")
    lm20_33 = load_summary(res / "lm20_3v3_sci_power_summary.csv")
    l15_18 = load_summary(res / "l15_sci_power_summary.csv")
    l15_33 = load_summary(res / "l15_3v3_sci_power_summary.csv")

    iv_ms = np.array([r["interval_us"] / 1000.0 for r in lm20_18 if r["mode"] == "connected_idle"])

    def series(rows, mode, key):
        return np.array([r[key] for r in rows if r["mode"] == mode])

    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 160})
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.5))
    fig.suptitle("nRF54LM20B vs nRF54L15 — Real BLE SCI Power Comparison (LE 2M, FSU = 60 µs, DCDC)", fontsize=13, fontweight="bold")

    # Top-left: 1.8V Current
    ax = axes[0, 0]
    ax.plot(iv_ms, series(lm20_18, "connected_idle", "avg_mA"), "o-", color="#1f77b4", lw=2, label="LM20 Idle @ 1.8V")
    ax.plot(iv_ms, series(l15_18, "connected_idle", "avg_mA"), "o--", color="#17becf", lw=2, label="L15 Idle @ 1.8V")
    ax.plot(iv_ms, series(lm20_18, "connected_active_gatt", "avg_mA"), "s-", color="#d62728", lw=2, label="LM20 Active @ 1.8V")
    ax.plot(iv_ms, series(l15_18, "connected_active_gatt", "avg_mA"), "s--", color="#ff7f0e", lw=2, label="L15 Active @ 1.8V")
    ax.axvline(7.5, color="#555", ls=":", lw=1.2)
    ax.set_xscale("log")
    ax.set_xticks(iv_ms)
    ax.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax.set_ylabel("Average Current (mA)")
    ax.set_title("1.8 V Supply — Average Current (mA)")
    ax.legend(fontsize=8.5)

    # Top-right: 3.3V Current
    ax = axes[0, 1]
    ax.plot(iv_ms, series(lm20_33, "connected_idle", "avg_mA"), "o-", color="#1f77b4", lw=2, label="LM20 Idle @ 3.3V")
    ax.plot(iv_ms, series(l15_33, "connected_idle", "avg_mA"), "o--", color="#17becf", lw=2, label="L15 Idle @ 3.3V")
    ax.plot(iv_ms, series(lm20_33, "connected_active_gatt", "avg_mA"), "s-", color="#d62728", lw=2, label="LM20 Active @ 3.3V")
    ax.plot(iv_ms, series(l15_33, "connected_active_gatt", "avg_mA"), "s--", color="#ff7f0e", lw=2, label="L15 Active @ 3.3V")
    ax.axvline(7.5, color="#555", ls=":", lw=1.2)
    ax.set_xscale("log")
    ax.set_xticks(iv_ms)
    ax.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax.set_ylabel("Average Current (mA)")
    ax.set_title("3.3 V Supply — Average Current (mA)")
    ax.legend(fontsize=8.5)

    # Bottom-left: Power (mW) @ 1.8V vs 3.3V (Idle)
    ax = axes[1, 0]
    ax.plot(iv_ms, series(lm20_18, "connected_idle", "avg_power_mW"), "o-", color="#1f77b4", lw=2, label="LM20 Idle @ 1.8V")
    ax.plot(iv_ms, series(l15_18, "connected_idle", "avg_power_mW"), "o--", color="#17becf", lw=2, label="L15 Idle @ 1.8V")
    ax.plot(iv_ms, series(lm20_33, "connected_idle", "avg_power_mW"), "^-", color="#9467bd", lw=1.8, label="LM20 Idle @ 3.3V")
    ax.plot(iv_ms, series(l15_33, "connected_idle", "avg_power_mW"), "^--", color="#2ca02c", lw=1.8, label="L15 Idle @ 3.3V")
    ax.axvline(7.5, color="#555", ls=":", lw=1.2)
    ax.set_xscale("log")
    ax.set_xticks(iv_ms)
    ax.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax.set_xlabel("Connection Interval (ms)")
    ax.set_ylabel("Average Power (mW)")
    ax.set_title("Connected Idle — Average Power (mW)")
    ax.legend(fontsize=8.5)

    # Bottom-right: % Power Savings of L15 vs LM20
    ax = axes[1, 1]
    pct_idle_18 = (series(l15_18, "connected_idle", "avg_uA") / series(lm20_18, "connected_idle", "avg_uA") - 1.0) * 100
    pct_act_18 = (series(l15_18, "connected_active_gatt", "avg_uA") / series(lm20_18, "connected_active_gatt", "avg_uA") - 1.0) * 100
    pct_idle_33 = (series(l15_33, "connected_idle", "avg_uA") / series(lm20_33, "connected_idle", "avg_uA") - 1.0) * 100
    pct_act_33 = (series(l15_33, "connected_active_gatt", "avg_uA") / series(lm20_33, "connected_active_gatt", "avg_uA") - 1.0) * 100
    ax.plot(iv_ms, pct_idle_18, "o-", color="#1f77b4", lw=2, label="Idle @ 1.8V")
    ax.plot(iv_ms, pct_act_18, "s-", color="#d62728", lw=2, label="Active GATT @ 1.8V")
    ax.plot(iv_ms, pct_idle_33, "o--", color="#17becf", lw=2, label="Idle @ 3.3V")
    ax.plot(iv_ms, pct_act_33, "s--", color="#ff7f0e", lw=2, label="Active GATT @ 3.3V")
    ax.axhline(0, color="#333", lw=1)
    ax.axvline(7.5, color="#555", ls=":", lw=1.2)
    ax.set_xscale("log")
    ax.set_xticks(iv_ms)
    ax.set_xticklabels([f"{x:g}" for x in iv_ms], rotation=30)
    ax.set_xlabel("Connection Interval (ms)")
    ax.set_ylabel("L15 vs LM20 Power Delta (%)")
    ax.set_title("nRF54L15 vs nRF54LM20B Relative Delta (Negative = L15 Lower)")
    ax.legend(fontsize=8.5)

    plt.tight_layout()
    out = fig_dir / "lm20_vs_l15_sci_comparison.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("Saved", out)


if __name__ == "__main__":
    main()
