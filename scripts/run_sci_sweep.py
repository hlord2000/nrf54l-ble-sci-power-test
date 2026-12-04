#!/usr/bin/env python3
"""
Automated BLE Shorter Connection Intervals (SCI) Power Sweep using PPK2 in Source Meter mode.

- Controls the Peer Central DK over UART (all logging & interval verification on Peer,
  zero UART/logging/LEDs on DUT).
- Powers the DUT via PPK2 Source Meter mode (default 1800 mV) with a clean cold POR
  before measuring to ensure zero SWD/CoreSight DAP leakage.
- Captures 100 kSPS gapless multi-second waveforms for:
    1. System ON Idle (radio OFF)
    2. BLE Advertising (100 ms fixed interval)
    3. Connected Idle across [625, 750, 1000, 1500, 2000, 4000, 7500, 30000] us
    4. Connected Active GATT (20B Write-with-Resp ping-pong) across the same intervals
- Writes summary CSV + zoomed 50 ms waveform slices for plotting.
"""

import argparse
import csv
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import serial
from ppk2_api.ppk2_api import PPK2_API

INTERVALS_US = [625, 750, 1000, 1500, 2000, 4000, 7500, 30000]


def open_ppk2(port: str, vdd_mv: int) -> PPK2_API:
    ppk2 = PPK2_API(port, timeout=0.5, write_timeout=1, exclusive=True)
    for attempt in range(4):
        ppk2.stop_measuring()
        t0 = time.time()
        while time.time() - t0 < 0.8:
            n = ppk2.ser.in_waiting
            if n:
                ppk2.ser.read(n)
            else:
                time.sleep(0.05)
        ppk2.ser.reset_input_buffer()
        ppk2.ser.reset_output_buffer()
        try:
            if ppk2.get_modifiers():
                break
        except UnicodeDecodeError:
            if attempt == 3:
                raise
            time.sleep(0.3)
    ppk2.use_source_meter()
    ppk2.set_source_voltage(vdd_mv)
    # Clean cold POR so J-Link CoreSight DAP is guaranteed off
    ppk2.toggle_DUT_power("OFF")
    time.sleep(0.4)
    ppk2.toggle_DUT_power("ON")
    time.sleep(0.4)
    return ppk2


def capture_ppk2(ppk2: PPK2_API, duration_s: float = 3.0, discard_s: float = 0.25) -> tuple[np.ndarray, float]:
    """Capture 100 kSPS samples in a tight loop to avoid USB/serial buffer drops."""
    ppk2.ser.reset_input_buffer()
    ppk2.start_measuring()

    # Discard initial transient
    t_start = time.perf_counter()
    while time.perf_counter() - t_start < discard_s:
        raw = ppk2.get_data()
        if raw != b"":
            ppk2.get_samples(raw)
        time.sleep(0.001)

    chunks = []
    t0 = time.perf_counter()
    while True:
        now = time.perf_counter()
        if now - t0 >= duration_s:
            break
        raw = ppk2.get_data()
        if raw != b"":
            samples, _ = ppk2.get_samples(raw)
            if samples:
                chunks.append(np.asarray(samples, dtype=np.float64))
        time.sleep(0.001)
    elapsed = time.perf_counter() - t0
    ppk2.stop_measuring()

    # Drain trailing bytes cleanly
    time.sleep(0.05)
    while ppk2.ser.in_waiting:
        ppk2.ser.read(ppk2.ser.in_waiting)
        time.sleep(0.01)

    if not chunks:
        raise RuntimeError("No PPK2 samples captured!")
    data = np.concatenate(chunks)
    return data, elapsed


class PeerController:
    def __init__(self, port: str, baud: int = 115200):
        self.ser = serial.Serial(port, baud, timeout=0.1)
        time.sleep(0.1)
        self.ser.reset_input_buffer()

    def close(self):
        self.ser.close()

    def drain(self, wait_s: float = 0.2) -> str:
        t0 = time.time()
        buf = ""
        while time.time() - t0 < wait_s:
            n = self.ser.in_waiting
            if n:
                buf += self.ser.read(n).decode(errors="replace")
            else:
                time.sleep(0.02)
        return buf

    def send_cmd(self, cmd: str, expect_regex: str | None = None, timeout_s: float = 3.0) -> str:
        self.ser.reset_input_buffer()
        self.ser.write((cmd + "\r\n").encode())
        t0 = time.time()
        buf = ""
        while time.time() - t0 < timeout_s:
            n = self.ser.in_waiting
            if n:
                buf += self.ser.read(n).decode(errors="replace")
                if expect_regex and re.search(expect_regex, buf):
                    time.sleep(0.05)
                    if self.ser.in_waiting:
                        buf += self.ser.read(self.ser.in_waiting).decode(errors="replace")
                    return buf
            else:
                time.sleep(0.02)
        return buf

    def wait_ready(self, timeout_s: float = 10.0) -> dict:
        t0 = time.time()
        buf = ""
        # Check if already connected & ready
        st = self.send_cmd("status", r"STATUS ", timeout_s=1.0)
        m = re.search(
            r"STATUS connected=(\d+) ready=(\d+) interval_us=(\d+) phy=(\S+) fsu_us=(\d+)", st
        )
        if m and int(m.group(1)) == 1 and int(m.group(2)) == 1:
            return {
                "interval_us": int(m.group(3)),
                "phy": m.group(4),
                "fsu_us": int(m.group(5)),
            }

        self.ser.write(b"connect\r\n")
        while time.time() - t0 < timeout_s:
            n = self.ser.in_waiting
            if n:
                buf += self.ser.read(n).decode(errors="replace")
                m = re.search(
                    r"EVT READY local_min=(\d+) peer_min=(\d+) common_min=(\d+) phy=(\S+) fsu_us=(\d+) interval_us=(\d+)",
                    buf,
                )
                if m:
                    return {
                        "local_min_us": int(m.group(1)),
                        "peer_min_us": int(m.group(2)),
                        "common_min_us": int(m.group(3)),
                        "phy": m.group(4),
                        "fsu_us": int(m.group(5)),
                        "interval_us": int(m.group(6)),
                    }
            time.sleep(0.05)
        raise RuntimeError(f"Peer failed to reach READY within {timeout_s}s. Output:\n{buf}")

    def set_interval(self, interval_us: int) -> int:
        out = self.send_cmd(
            f"interval {interval_us}",
            expect_regex=r"EVT INTERVAL status=\S+ interval_us=\d+",
            timeout_s=4.0,
        )
        m = re.search(r"EVT INTERVAL status=0 interval_us=(\d+)", out)
        if not m:
            raise RuntimeError(f"Failed to set interval {interval_us} us! Output:\n{out}")
        actual = int(m.group(1))
        if actual != interval_us:
            raise RuntimeError(f"Requested {interval_us} us, but negotiated {actual} us!")
        return actual


def summarize(
    mode: str,
    interval_us: int,
    vdd_v: float,
    samples_uA: np.ndarray,
    elapsed_s: float,
    idle_floor_uA: float,
    phy: str = "2M",
    fsu_us: int = 60,
    tx_ok: int = 0,
    tx_err: int = 0,
    avg_rtt_us: int = 0,
) -> dict:
    avg_uA = float(np.mean(samples_uA))
    avg_mA = avg_uA / 1000.0
    p10_uA = float(np.percentile(samples_uA, 10))
    p50_uA = float(np.percentile(samples_uA, 50))
    p99_9_mA = float(np.percentile(samples_uA, 99.9) / 1000.0)
    peak_mA = float(np.max(samples_uA) / 1000.0)
    min_uA = float(np.min(samples_uA))
    power_mW = vdd_v * avg_mA
    fs_sps = len(samples_uA) / elapsed_s

    if interval_us > 0:
        charge_per_event_uC = avg_uA * (interval_us / 1e6)
        net_charge_per_event_uC = max(0.0, avg_uA - idle_floor_uA) * (interval_us / 1e6)
        pkt_per_s = tx_ok / elapsed_s if tx_ok > 0 else 0.0
    else:
        charge_per_event_uC = 0.0
        net_charge_per_event_uC = 0.0
        pkt_per_s = 0.0

    return {
        "mode": mode,
        "interval_us": interval_us,
        "vdd_V": vdd_v,
        "phy": phy,
        "fsu_us": fsu_us,
        "duration_s": round(elapsed_s, 3),
        "samples": len(samples_uA),
        "sample_rate_sps": round(fs_sps, 1),
        "avg_uA": round(avg_uA, 2),
        "avg_mA": round(avg_mA, 4),
        "sleep_floor_p10_uA": round(p10_uA, 2),
        "median_uA": round(p50_uA, 2),
        "min_uA": round(min_uA, 2),
        "p99_9_mA": round(p99_9_mA, 3),
        "peak_mA": round(peak_mA, 3),
        "avg_power_mW": round(power_mW, 4),
        "charge_per_event_uC": round(charge_per_event_uC, 4),
        "net_charge_per_event_uC": round(net_charge_per_event_uC, 4),
        "tx_ok": tx_ok,
        "tx_err": tx_err,
        "pkt_per_s": round(pkt_per_s, 1),
        "avg_rtt_us": avg_rtt_us,
    }


def save_waveform_slice(out_dir: Path, name: str, samples_uA: np.ndarray, fs_sps: float, window_ms: float = 50.0):
    out_dir.mkdir(parents=True, exist_ok=True)
    n_pts = min(len(samples_uA), int(round(fs_sps * (window_ms / 1000.0))))
    # Take slice from the middle of the capture for clean steady-state
    start = max(0, (len(samples_uA) - n_pts) // 2)
    sl = samples_uA[start : start + n_pts]
    t_ms = np.arange(len(sl)) * (1000.0 / fs_sps)
    path = out_dir / f"{name}.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_ms", "current_uA"])
        for t, val in zip(t_ms, sl):
            w.writerow([f"{t:.4f}", f"{val:.2f}"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dut", required=True, choices=["lm20", "l15"])
    ap.add_argument("--tag", default=None, help="Output file tag (defaults to --dut)")
    ap.add_argument("--ppk2-port", default="/dev/ttyACM5")
    ap.add_argument("--peer-port", default="/dev/ttyACM1")
    ap.add_argument("--vdd-mv", type=int, default=1800)
    ap.add_argument("--duration", type=float, default=3.0)
    args = ap.parse_args()

    tag = args.tag or args.dut
    vdd_v = args.vdd_mv / 1000.0
    root = Path(__file__).resolve().parent.parent
    results_dir = root / "results"
    wf_dir = results_dir / f"waveforms_{tag}"
    results_dir.mkdir(parents=True, exist_ok=True)
    wf_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== SCI Power Sweep: DUT={args.dut.upper()} ({tag}), VDD={args.vdd_mv} mV (Source Meter) ===")
    ppk2 = open_ppk2(args.ppk2_port, args.vdd_mv)
    peer = PeerController(args.peer_port)

    rows = []
    try:
        # 1. Wait for initial connection & SCI/FSU setup
        info = peer.wait_ready(timeout_s=12.0)
        print(f"Link READY: {info}")
        phy = info.get("phy", "2M")
        fsu_us = info.get("fsu_us", 60)

        # 2. Measure true System ON Idle (Radio OFF) via quiet sleep
        print("\n[1/4] Measuring System ON Idle (Radio OFF, 8s quiet sleep)...")
        peer.send_cmd("sleep 8", expect_regex=r"EVT DISCONNECTED", timeout_s=4.0)
        time.sleep(1.0)  # let disconnect fully settle into System ON idle
        samples, elapsed = capture_ppk2(ppk2, duration_s=3.5, discard_s=0.3)
        idle_floor_uA = float(np.mean(samples))
        row = summarize("system_on_idle", 0, vdd_v, samples, elapsed, idle_floor_uA, phy="OFF", fsu_us=0)
        rows.append(row)
        save_waveform_slice(wf_dir, "system_on_idle", samples, row["sample_rate_sps"], window_ms=50.0)
        print(
            f"  -> System ON Idle: avg={row['avg_uA']:.2f} uA, p10={row['sleep_floor_p10_uA']:.2f} uA, "
            f"power={row['avg_power_mW']*1000:.2f} uW ({row['sample_rate_sps']:.0f} SPS)"
        )

        # Wait for DUT sleep to expire and resume 100 ms advertising
        print("\n[2/4] Waiting for DUT to resume 100 ms Advertising...")
        time.sleep(5.0)
        samples, elapsed = capture_ppk2(ppk2, duration_s=args.duration, discard_s=0.3)
        row = summarize("adv_100ms", 100000, vdd_v, samples, elapsed, idle_floor_uA, phy="1M", fsu_us=0)
        rows.append(row)
        save_waveform_slice(wf_dir, "adv_100ms", samples, row["sample_rate_sps"], window_ms=250.0)
        print(
            f"  -> Adv 100 ms: avg={row['avg_uA']:.2f} uA, p10={row['sleep_floor_p10_uA']:.2f} uA, "
            f"peak={row['peak_mA']:.2f} mA, power={row['avg_power_mW']:.4f} mW"
        )

        # Reconnect for connected SCI sweep
        print("\n[3/4] Reconnecting for Connected IDLE SCI sweep...")
        info = peer.wait_ready(timeout_s=12.0)
        phy = info.get("phy", "2M")
        fsu_us = info.get("fsu_us", 60)
        print(f"Reconnected READY: {info}")

        for iv in INTERVALS_US:
            actual = peer.set_interval(iv)
            time.sleep(0.35)  # let connection rate update settle completely
            samples, elapsed = capture_ppk2(ppk2, duration_s=args.duration, discard_s=0.25)
            row = summarize("connected_idle", actual, vdd_v, samples, elapsed, idle_floor_uA, phy=phy, fsu_us=fsu_us)
            rows.append(row)
            win_ms = 20.0 if iv <= 2000 else (40.0 if iv <= 7500 else 100.0)
            save_waveform_slice(wf_dir, f"idle_{actual}us", samples, row["sample_rate_sps"], window_ms=win_ms)
            print(
                f"  -> Idle {actual:5d} us: avg={row['avg_uA']:8.2f} uA ({row['avg_mA']:.4f} mA), "
                f"p10={row['sleep_floor_p10_uA']:5.2f} uA, peak={row['peak_mA']:5.2f} mA, "
                f"P={row['avg_power_mW']:.4f} mW, Q={row['charge_per_event_uC']:.4f} uC/evt"
            )

        # 4. Connected ACTIVE GATT (20B Write-with-Response ping-pong)
        print("\n[4/4] Measuring Connected ACTIVE GATT (20B Write-with-Resp) SCI sweep...")
        for iv in INTERVALS_US:
            actual = peer.set_interval(iv)
            time.sleep(0.25)
            peer.send_cmd("traffic on", expect_regex=r"EVT TRAFFIC on", timeout_s=2.0)
            time.sleep(0.25)  # ramp up traffic
            t_cap0 = time.perf_counter()
            samples, elapsed = capture_ppk2(ppk2, duration_s=args.duration, discard_s=0.15)
            t_cap_total = time.perf_counter() - t_cap0
            out = peer.send_cmd("traffic off", expect_regex=r"EVT TRAFFIC off", timeout_s=2.0)
            m = re.search(r"tx_ok=(\d+) tx_err=(\d+) avg_rtt_us=(\d+)", out)
            tx_ok = int(m.group(1)) if m else 0
            tx_err = int(m.group(2)) if m else 0
            avg_rtt = int(m.group(3)) if m else 0
            # Note: traffic ran for ~0.25s + t_cap_total, scale pkt/s accurately by total active duration
            row = summarize(
                "connected_active_gatt",
                actual,
                vdd_v,
                samples,
                elapsed,
                idle_floor_uA,
                phy=phy,
                fsu_us=fsu_us,
                tx_ok=tx_ok,
                tx_err=tx_err,
                avg_rtt_us=avg_rtt,
            )
            row["pkt_per_s"] = round(tx_ok / (0.25 + t_cap_total), 1)
            rows.append(row)
            win_ms = 20.0 if iv <= 2000 else (40.0 if iv <= 7500 else 100.0)
            save_waveform_slice(wf_dir, f"active_{actual}us", samples, row["sample_rate_sps"], window_ms=win_ms)
            print(
                f"  -> Active {actual:5d} us: avg={row['avg_uA']:8.2f} uA ({row['avg_mA']:.4f} mA), "
                f"p10={row['sleep_floor_p10_uA']:5.2f} uA, peak={row['peak_mA']:5.2f} mA, "
                f"P={row['avg_power_mW']:.4f} mW, Q={row['charge_per_event_uC']:.4f} uC/evt, "
                f"RTT={avg_rtt:5d} us, {row['pkt_per_s']:6.1f} pkt/s (err={tx_err})"
            )

        # Save CSV summary
        csv_path = results_dir / f"{tag}_sci_power_summary.csv"
        fieldnames = list(rows[0].keys())
        with open(csv_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(rows)
        print(f"\nSaved summary CSV to {csv_path}")

    finally:
        peer.close()
        ppk2.stop_measuring()


if __name__ == "__main__":
    main()
