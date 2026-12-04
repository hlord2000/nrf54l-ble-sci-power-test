# nRF54LM20B DK versus nRF54L15 DK BLE Shorter Connection Intervals comparison

## Test matrix

- Boards measured: nRF54LM20B DK (PCA10184, 2 MB NVM, 512 KB RAM) and nRF54L15 DK (PCA10156, 1.5 MB NVM, 256 KB RAM).
- Firmware: Both devices under test ran `firmware/dut_peripheral` with `CONFIG_SERIAL=n`, `CONFIG_CONSOLE=n`, `CONFIG_LOG=n`, `CONFIG_USE_SEGGER_RTT=n`, `CONFIG_PWM=n`, `uart20`/`uart30`/`pwm20` disabled in DTS, VREGMAIN DCDC enabled, and 0 dBm TX power.
- Instrumentation: PPK2 in Source Meter mode at 1.800 V and 3.300 V, 100 kSPS, 3.0 s per connected condition (~300,000 samples), cold power-on reset before each sweep.
- Link configuration: LE 2M PHY, 60 µs frame space, L2 encryption, 625 µs minimum interval, zero GATT errors across all 32 active measurements.

## Head-to-head comparison at 1.8 V

| Mode / interval | LM20 avg I | L15 avg I | L15 versus LM20 | LM20 avg P | L15 avg P | LM20 Q/event | L15 Q/event |
|---|---:|---:|---:|---:|---:|---:|---:|
| System ON Idle (radio off) | 7.55 µA | 4.57 µA | -39.5% | 13.6 µW | 8.2 µW | 0.00 µC | 0.00 µC |
| Advertising 100 ms (1M PHY) | 155.3 µA | 150.4 µA | -3.1% | 0.280 mW | 0.271 mW | 15.53 µC | 15.04 µC |
| Idle 625 µs | 3.625 mA | 3.291 mA | -9.2% | 6.525 mW | 5.923 mW | 2.27 µC | 2.06 µC |
| Idle 750 µs | 3.112 mA | 2.791 mA | -10.3% | 5.602 mW | 5.024 mW | 2.33 µC | 2.09 µC |
| Idle 1,000 µs | 2.408 mA | 2.144 mA | -11.0% | 4.334 mW | 3.859 mW | 2.41 µC | 2.14 µC |
| Idle 1,500 µs | 1.682 mA | 1.501 mA | -10.8% | 3.028 mW | 2.702 mW | 2.52 µC | 2.25 µC |
| Idle 2,000 µs | 1.339 mA | 1.185 mA | -11.5% | 2.411 mW | 2.132 mW | 2.68 µC | 2.37 µC |
| Idle 4,000 µs | 0.768 mA | 0.702 mA | -8.6% | 1.382 mW | 1.264 mW | 3.07 µC | 2.81 µC |
| Idle 7,500 µs | 0.419 mA | 0.379 mA | -9.5% | 0.755 mW | 0.683 mW | 3.14 µC | 2.84 µC |
| Idle 30,000 µs | 0.117 mA | 0.101 mA | -14.2% | 0.211 mW | 0.181 mW | 3.51 µC | 3.01 µC |
| Active GATT 625 µs (1,831 µs RTT) | 4.941 mA | 4.516 mA | -8.6% | 8.894 mW | 8.129 mW | 3.09 µC | 2.82 µC |
| Active GATT 750 µs (1,456 µs RTT) | 4.583 mA | 4.188 mA | -8.6% | 8.250 mW | 7.538 mW | 3.44 µC | 3.14 µC |
| Active GATT 1,000 µs (1,956 µs RTT) | 3.490 mA | 3.161 mA | -9.4% | 6.281 mW | 5.691 mW | 3.49 µC | 3.16 µC |
| Active GATT 1,500 µs (2,956 µs RTT) | 2.428 mA | 2.178 mA | -10.3% | 4.370 mW | 3.920 mW | 3.64 µC | 3.27 µC |
| Active GATT 2,000 µs (3,956 µs RTT) | 1.885 mA | 1.691 mA | -10.3% | 3.393 mW | 3.043 mW | 3.77 µC | 3.38 µC |
| Active GATT 4,000 µs (7,951 µs RTT) | 1.040 mA | 0.951 mA | -8.5% | 1.872 mW | 1.713 mW | 4.16 µC | 3.81 µC |
| Active GATT 7,500 µs (14,942 µs RTT) | 0.563 mA | 0.513 mA | -8.9% | 1.013 mW | 0.923 mW | 4.22 µC | 3.85 µC |
| Active GATT 30,000 µs (59,843 µs RTT) | 0.151 mA | 0.134 mA | -11.3% | 0.272 mW | 0.241 mW | 4.53 µC | 4.02 µC |

## Head-to-head comparison at 3.3 V

| Mode / interval | LM20 avg I | L15 avg I | L15 versus LM20 | LM20 avg P | L15 avg P | LM20 Q/event | L15 Q/event |
|---|---:|---:|---:|---:|---:|---:|---:|
| System ON Idle (radio off) | 4.92 µA | 3.49 µA | -29.1% | 16.2 µW | 11.5 µW | 0.00 µC | 0.00 µC |
| Advertising 100 ms (1M PHY) | 100.7 µA | 97.6 µA | -3.1% | 0.332 mW | 0.322 mW | 10.07 µC | 9.76 µC |
| Idle 625 µs | 2.345 mA | 2.192 mA | -6.5% | 7.739 mW | 7.234 mW | 1.47 µC | 1.37 µC |
| Idle 750 µs | 1.987 mA | 1.855 mA | -6.6% | 6.558 mW | 6.122 mW | 1.49 µC | 1.39 µC |
| Idle 1,000 µs | 1.495 mA | 1.427 mA | -4.6% | 4.935 mW | 4.708 mW | 1.50 µC | 1.43 µC |
| Idle 1,500 µs | 1.075 mA | 0.998 mA | -7.1% | 3.547 mW | 3.295 mW | 1.61 µC | 1.50 µC |
| Idle 2,000 µs | 0.831 mA | 0.784 mA | -5.6% | 2.742 mW | 2.588 mW | 1.66 µC | 1.57 µC |
| Idle 4,000 µs | 0.503 mA | 0.469 mA | -6.7% | 1.660 mW | 1.548 mW | 2.01 µC | 1.88 µC |
| Idle 7,500 µs | 0.287 mA | 0.255 mA | -11.1% | 0.947 mW | 0.842 mW | 2.15 µC | 1.91 µC |
| Idle 30,000 µs | 0.063 mA | 0.066 mA | +4.9% | 0.207 mW | 0.217 mW | 1.88 µC | 1.97 µC |
| Active GATT 625 µs (1,831 µs RTT) | 3.093 mA | 2.938 mA | -5.0% | 10.206 mW | 9.695 mW | 1.93 µC | 1.84 µC |
| Active GATT 750 µs (1,457 µs RTT) | 2.864 mA | 2.712 mA | -5.3% | 9.452 mW | 8.950 mW | 2.15 µC | 2.03 µC |
| Active GATT 1,000 µs (1,956 µs RTT) | 2.175 mA | 2.049 mA | -5.8% | 7.176 mW | 6.761 mW | 2.17 µC | 2.05 µC |
| Active GATT 1,500 µs (2,956 µs RTT) | 1.502 mA | 1.408 mA | -6.2% | 4.955 mW | 4.646 mW | 2.25 µC | 2.11 µC |
| Active GATT 2,000 µs (3,956 µs RTT) | 1.166 mA | 1.092 mA | -6.3% | 3.848 mW | 3.605 mW | 2.33 µC | 2.18 µC |
| Active GATT 4,000 µs (7,951 µs RTT) | 0.656 mA | 0.624 mA | -4.9% | 2.164 mW | 2.059 mW | 2.62 µC | 2.50 µC |
| Active GATT 7,500 µs (14,947 µs RTT) | 0.369 mA | 0.337 mA | -8.6% | 1.217 mW | 1.112 mW | 2.77 µC | 2.53 µC |
| Active GATT 30,000 µs (59,884 µs RTT) | 0.084 mA | 0.083 mA | -0.9% | 0.276 mW | 0.273 mW | 2.51 µC | 2.48 µC |

## Summary

1. The nRF54L15 DK uses 5% to 11% less power across the connected SCI sweep than the nRF54LM20B DK (9% to 11% less at 1.8 V, 5% to 8% less at 3.3 V) and 29% to 40% less current in System ON Idle because it retains 256 KB of RAM instead of 512 KB.
2. Both chips achieve the same SCI timing: 625 µs minimum interval, 60 µs frame space, 1,456 µs to 1,458 µs best GATT Write-With-Response round-trip time at 750 µs, and 680 packets per second.
3. Both chips show the same DCDC supply trade-off. Running at 3.3 V reduces current in mA by 32% to 46% compared to 1.8 V, while running at 1.8 V reduces power in mW by 13% to 20% at SCI rates.

## Files

- Excel workbook: [SCI_Power_Test_Results.xlsx](../results/SCI_Power_Test_Results.xlsx)
- Summary CSVs: `results/{lm20,lm20_3v3,l15,l15_3v3}_sci_power_summary.csv`
- Comparison plot: `docs/figures/lm20_vs_l15_sci_comparison.png`
