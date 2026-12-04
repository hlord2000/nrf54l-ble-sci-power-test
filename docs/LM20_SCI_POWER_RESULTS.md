# nRF54LM20B DK BLE Shorter Connection Intervals power results

## Test setup

| Parameter | Value |
|---|---|
| Device under test | nRF54LM20B DK (PCA10184, NRF54LM20B_xxAA_ENGB) |
| Peer controller | nRF54L15 DK (PCA10156, NRF54L15_xxAA_REV2) |
| Power instrument | PPK2 in Source Meter mode at 1.800 V and 3.300 V |
| Sampling | 100 kSPS, 3.0 s per connected condition (~300,000 samples), 3.5 s for System ON Idle |
| SDK | nRF Connect SDK v3.4.99, Zephyr 4.4.99, SoftDevice Controller |
| BLE link | LE 2M PHY, 60 µs frame space, L2 encryption, 0 dBm TX, subrate 1, latency 0 |
| Hardware minimum interval | 625 µs on both controllers |
| Low-power config | `CONFIG_SERIAL=n`, `CONFIG_CONSOLE=n`, `CONFIG_LOG=n`, `CONFIG_USE_SEGGER_RTT=n`, `CONFIG_PWM=n`, `uart20`/`uart30`/`pwm20` disabled in DTS, VREGMAIN DCDC enabled, cold PPK2 power-on reset before capture |

## Baseline power at 1.8 V

| Mode | Avg current (µA) | Sleep floor p10 (µA) | Peak p99.9 (mA) | Avg power | Charge per event (µC) |
|---|---:|---:|---:|---:|---:|
| System ON Idle (radio off) | 7.55 | 4.17 | 0.015 | 13.60 µW | 0.00 |
| BLE advertising (100 ms, 1M PHY) | 155.30 | 0.57 | 9.015 | 0.2795 mW | 15.53 |

## Connected idle at 1.8 V

Empty BLE connection events on LE 2M PHY with 60 µs frame space.

| Interval (µs) | Rate (Hz) | Avg current (µA) | Avg current (mA) | Sleep floor p10 (µA) | Peak p99.9 (mA) | Avg power (mW) | Charge per event (µC) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 625 | 1,600.0 | 3,625.11 | 3.6251 | 147.15 | 10.251 | 6.5252 | 2.2657 |
| 750 | 1,333.3 | 3,112.24 | 3.1122 | 64.61 | 10.331 | 5.6020 | 2.3342 |
| 1,000 | 1,000.0 | 2,407.99 | 2.4080 | 129.26 | 10.238 | 4.3344 | 2.4080 |
| 1,500 | 666.7 | 1,681.94 | 1.6819 | 131.00 | 10.191 | 3.0275 | 2.5229 |
| 2,000 | 500.0 | 1,339.19 | 1.3392 | 135.37 | 10.094 | 2.4105 | 2.6784 |
| 4,000 | 250.0 | 767.86 | 0.7679 | 3.60 | 10.051 | 1.3821 | 3.0714 |
| 7,500 | 133.3 | 419.21 | 0.4192 | 2.02 | 9.678 | 0.7546 | 3.1441 |
| 30,000 | 33.3 | 117.14 | 0.1171 | 0.61 | 8.887 | 0.2109 | 3.5143 |

## Connected active GATT at 1.8 V

Continuous 20-byte GATT Write-With-Response ping-pong on LE 2M PHY with 60 µs frame space and zero GATT errors.

| Interval (µs) | Avg current (µA) | Avg current (mA) | Sleep floor p10 (µA) | Peak p99.9 (mA) | Avg power (mW) | Charge per event (µC) | Mean RTT (µs) | Rate (pkt/s) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 625 | 4,940.89 | 4.9409 | 220.91 | 11.680 | 8.8936 | 3.0881 | 1,832 | 543.7 |
| 750 | 4,583.22 | 4.5832 | 189.65 | 11.500 | 8.2498 | 3.4374 | 1,457 | 679.7 |
| 1,000 | 3,489.54 | 3.4895 | 147.59 | 11.547 | 6.2812 | 3.4895 | 1,956 | 510.0 |
| 1,500 | 2,427.57 | 2.4276 | 143.22 | 11.500 | 4.3696 | 3.6414 | 2,957 | 340.0 |
| 2,000 | 1,884.71 | 1.8847 | 155.89 | 11.453 | 3.3925 | 3.7694 | 3,959 | 255.1 |
| 4,000 | 1,040.01 | 1.0400 | 3.86 | 11.406 | 1.8720 | 4.1600 | 7,956 | 127.7 |
| 7,500 | 562.77 | 0.5628 | 2.11 | 11.313 | 1.0130 | 4.2208 | 14,999 | 68.1 |
| 30,000 | 151.14 | 0.1511 | 0.61 | 10.985 | 0.2720 | 4.5341 | 59,847 | 17.2 |

## Supply voltage comparison: 1.8 V versus 3.3 V

`zephyr/soc/nordic/nrf54l/soc.c` enables VREGMAIN DCDC directly from DTS (`regulator-initial-mode = <0x1>`). Compared against the Nordic nRF54LM20A/B preliminary datasheet at 3.0 V DCDC:

- System ON Idle with 512 KB RAM and GRTC is specified at 4.0 µA at 3.0 V. We measured 4.92 µA average (2.35 µA floor) at 3.3 V and 7.55 µA average at 1.8 V.
- BLE TX at 0 dBm is specified at 4.8 mA to 5.0 mA at 3.0 V. We measured 5.06 mA to 5.39 mA (`p99.9` at 30 ms idle and 100 ms advertising) at 3.3 V, and 8.89 mA to 10.3 mA at 1.8 V.

| Mode / interval | 1.8 V avg I | 3.3 V avg I | Ratio (1.8 V / 3.3 V) | 1.8 V avg P | 3.3 V avg P | 1.8 V Q/event | 3.3 V Q/event |
|---|---:|---:|---:|---:|---:|---:|---:|
| System ON Idle (radio off) | 7.55 µA | 4.92 µA | 1.53x | 13.6 µW | 16.2 µW | 0.00 µC | 0.00 µC |
| Advertising 100 ms (1M PHY) | 155.3 µA | 100.7 µA | 1.54x | 0.280 mW | 0.332 mW | 15.53 µC | 10.07 µC |
| Idle 625 µs | 3.625 mA | 2.345 mA | 1.55x | 6.525 mW | 7.739 mW | 2.27 µC | 1.47 µC |
| Idle 750 µs | 3.112 mA | 1.987 mA | 1.57x | 5.602 mW | 6.558 mW | 2.33 µC | 1.49 µC |
| Idle 1,000 µs | 2.408 mA | 1.495 mA | 1.61x | 4.334 mW | 4.935 mW | 2.41 µC | 1.50 µC |
| Idle 1,500 µs | 1.682 mA | 1.075 mA | 1.56x | 3.028 mW | 3.547 mW | 2.52 µC | 1.61 µC |
| Idle 2,000 µs | 1.339 mA | 0.831 mA | 1.61x | 2.411 mW | 2.742 mW | 2.68 µC | 1.66 µC |
| Idle 4,000 µs | 0.768 mA | 0.503 mA | 1.53x | 1.382 mW | 1.660 mW | 3.07 µC | 2.01 µC |
| Idle 7,500 µs | 0.419 mA | 0.287 mA | 1.46x | 0.755 mW | 0.947 mW | 3.14 µC | 2.15 µC |
| Idle 30,000 µs | 0.117 mA | 0.063 mA | 1.87x | 0.211 mW | 0.207 mW | 3.51 µC | 1.88 µC |
| Active GATT 625 µs | 4.941 mA | 3.093 mA | 1.60x | 8.894 mW | 10.206 mW | 3.09 µC | 1.93 µC |
| Active GATT 750 µs | 4.583 mA | 2.864 mA | 1.60x | 8.250 mW | 9.452 mW | 3.44 µC | 2.15 µC |
| Active GATT 1,000 µs | 3.490 mA | 2.175 mA | 1.60x | 6.281 mW | 7.176 mW | 3.49 µC | 2.17 µC |
| Active GATT 1,500 µs | 2.428 mA | 1.502 mA | 1.62x | 4.370 mW | 4.955 mW | 3.64 µC | 2.25 µC |
| Active GATT 2,000 µs | 1.885 mA | 1.166 mA | 1.62x | 3.393 mW | 3.848 mW | 3.77 µC | 2.33 µC |
| Active GATT 4,000 µs | 1.040 mA | 0.656 mA | 1.59x | 1.872 mW | 2.164 mW | 4.16 µC | 2.62 µC |
| Active GATT 7,500 µs | 0.563 mA | 0.369 mA | 1.53x | 1.013 mW | 1.217 mW | 4.22 µC | 2.77 µC |
| Active GATT 30,000 µs | 0.151 mA | 0.084 mA | 1.81x | 0.272 mW | 0.276 mW | 4.53 µC | 2.51 µC |

## Key observations

1. Both controllers support 625 µs SCI with 60 µs frame space on LE 2M PHY.
2. Between 2.0 ms and 4.0 ms, the SoftDevice Controller changes HFXO sleep behavior. At 4.0 ms and above, the HFXO powers down between events and the floor drops to 0.6 µA to 3.6 µA. At 2.0 ms and below, the HFXO stays active between events at 130 µA to 147 µA, and total charge per event drops from 3.07 µC to 2.27 µC at 1.8 V.
3. For GATT Write-With-Response, 750 µs gives the lowest round-trip time at 1.46 ms and 680 packets per second. At 625 µs, host ATT turnaround misses the next event and moves to the following event, raising round-trip time to 1.83 ms at 544 packets per second.
4. Moving from 7.5 ms to 1.0 ms cuts GATT round-trip time by 7.5x (15.0 ms to 1.96 ms) while increasing idle current by 5.7x (419 µA to 2.41 mA) and active GATT power by 6.2x (1.01 mW to 6.28 mW) at 1.8 V.

## Data and plots

- Summary CSVs: [lm20_sci_power_summary.csv](../results/lm20_sci_power_summary.csv) (1.8 V), [lm20_3v3_sci_power_summary.csv](../results/lm20_3v3_sci_power_summary.csv) (3.3 V)
- Waveform slices: `results/waveforms_lm20/` (1.8 V), `results/waveforms_lm20_3v3/` (3.3 V)
- Plots: `docs/figures/lm20_1v8_vs_3v3_comparison.png`, `docs/figures/lm20_sci_power_vs_interval.png`, `docs/figures/lm20_sci_charge_and_latency.png`, `docs/figures/lm20_sci_waveforms.png`
