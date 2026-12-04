# nRF54L series BLE Shorter Connection Intervals power benchmark

This repository contains firmware, automation scripts, and power measurements for Bluetooth LE Shorter Connection Intervals (SCI) and Frame Space Update (FSU) on the Nordic Semiconductor nRF54LM20B DK (PCA10184) and nRF54L15 DK (PCA10156). All measurements use a Power Profiler Kit II (PPK2) in Source Meter mode at 1.8 V and 3.3 V with a 100 kSPS sample rate.

![nRF54LM20B versus nRF54L15 SCI power comparison](docs/figures/lm20_vs_l15_sci_comparison.png)

## Key findings

1. Both the nRF54LM20B DK and the nRF54L15 DK support a 625 µs minimum connection interval (1,600 Hz) with a 60 µs frame space on the LE 2M PHY under nRF Connect SDK v3.4.99 and Zephyr 4.4.99.
2. The nRF54L15 DK draws 5% to 11% less power across the connected SCI sweep than the nRF54LM20B DK. In System ON Idle with the radio off, the nRF54L15 DK draws 3.49 µA at 3.3 V and 4.57 µA at 1.8 V, compared to 4.92 µA at 3.3 V and 7.55 µA at 1.8 V on the nRF54LM20B DK. The nRF54L15 retains 256 KB of RAM, whereas the nRF54LM20B retains 512 KB.
3. For host-level GATT Write-With-Response traffic, 750 µs produces the lowest round-trip time at 1.46 ms and 680 packets per second with zero errors. From 30 ms down to 750 µs, round-trip time scales as twice the connection interval. At 625 µs, the Zephyr host ATT response misses the next connection event and lands in the following event, increasing round-trip time to 1.83 ms at 544 packets per second while drawing more power.
4. At intervals of 4.0 ms and above, both chips shut down the HFXO between connection events and drop to a 0.6 µA to 3.6 µA sleep floor. At intervals of 2.0 ms and below, the SoftDevice Controller keeps the HFXO running between events. The inter-event floor rises to between 57 µA and 150 µA, while total charge per event drops because the crystal does not restart on every event. On the nRF54L15 DK at 3.3 V, idle charge per event is 1.37 µC at 625 µs versus 1.91 µC at 7.5 ms.
5. With the internal VREGMAIN DCDC buck converter enabled, supplying 3.3 V lowers current draw by 32% to 46% compared to 1.8 V. Supplying 1.8 V lowers total power in milliwatts by 13% to 20% across SCI intervals because the buck converter runs at a smaller step-down ratio.

## Head-to-head results

All connected measurements use LE 2M PHY, 60 µs frame space, 0 dBm TX power, L2 encryption, VREGMAIN DCDC mode, and zero GATT errors.

| Condition | LM20 at 1.8 V | L15 at 1.8 V | L15 delta at 1.8 V | LM20 at 3.3 V | L15 at 3.3 V | L15 delta at 3.3 V |
|---|---:|---:|---:|---:|---:|---:|
| System ON Idle (radio off) | 7.55 µA (13.6 µW) | 4.57 µA (8.2 µW) | -39.5% | 4.92 µA (16.2 µW) | 3.49 µA (11.5 µW) | -29.1% |
| Advertising 100 ms (1M PHY) | 155.3 µA | 150.4 µA | -3.1% | 100.7 µA | 97.6 µA | -3.1% |
| Idle 625 µs | 3.625 mA | 3.291 mA | -9.2% | 2.345 mA | 2.192 mA | -6.5% |
| Idle 750 µs | 3.112 mA | 2.791 mA | -10.3% | 1.987 mA | 1.855 mA | -6.6% |
| Idle 1,000 µs | 2.408 mA | 2.144 mA | -11.0% | 1.495 mA | 1.427 mA | -4.6% |
| Idle 1,500 µs | 1.682 mA | 1.501 mA | -10.8% | 1.075 mA | 0.998 mA | -7.1% |
| Idle 2,000 µs | 1.339 mA | 1.185 mA | -11.5% | 0.831 mA | 0.784 mA | -5.6% |
| Idle 4,000 µs | 0.768 mA | 0.702 mA | -8.6% | 0.503 mA | 0.469 mA | -6.7% |
| Idle 7,500 µs | 0.419 mA | 0.379 mA | -9.5% | 0.287 mA | 0.255 mA | -11.1% |
| Idle 30,000 µs | 0.117 mA | 0.101 mA | -14.2% | 0.063 mA | 0.066 mA | +4.9% |
| Active GATT 625 µs (1,831 µs RTT) | 4.941 mA | 4.516 mA | -8.6% | 3.093 mA | 2.938 mA | -5.0% |
| Active GATT 750 µs (1,457 µs RTT) | 4.583 mA | 4.188 mA | -8.6% | 2.864 mA | 2.712 mA | -5.3% |
| Active GATT 1,000 µs (1,956 µs RTT) | 3.490 mA | 3.161 mA | -9.4% | 2.175 mA | 2.049 mA | -5.8% |
| Active GATT 1,500 µs (2,956 µs RTT) | 2.428 mA | 2.178 mA | -10.3% | 1.502 mA | 1.408 mA | -6.2% |
| Active GATT 2,000 µs (3,956 µs RTT) | 1.885 mA | 1.691 mA | -10.3% | 1.166 mA | 1.092 mA | -6.3% |
| Active GATT 4,000 µs (7,951 µs RTT) | 1.040 mA | 0.951 mA | -8.5% | 0.656 mA | 0.624 mA | -4.9% |
| Active GATT 7,500 µs (14,947 µs RTT) | 0.563 mA | 0.513 mA | -8.9% | 0.369 mA | 0.337 mA | -8.6% |
| Active GATT 30,000 µs (59,884 µs RTT) | 0.151 mA | 0.134 mA | -11.3% | 0.084 mA | 0.083 mA | -0.9% |

### Voltage scaling and waveforms

![nRF54LM20B 1.8 V versus 3.3 V comparison](docs/figures/lm20_1v8_vs_3v3_comparison.png)
![nRF54LM20B 100 kSPS waveforms](docs/figures/lm20_sci_waveforms.png)

## Measurement setup

The device under test runs `firmware/dut_peripheral` with all non-radio peripherals turned off:

- `CONFIG_SERIAL=n`, `CONFIG_CONSOLE=n`, `CONFIG_UART_CONSOLE=n`, `CONFIG_LOG=n`, `CONFIG_USE_SEGGER_RTT=n`, and `CONFIG_PWM=n`.
- Board devicetree overlays disable `uart20`, `uart30`, and `pwm20`.
- No LEDs or polling timers run on the device under test. The `main` thread sleeps in `k_sleep(K_FOREVER)`.
- Before each sweep, the PPK2 cycles power off and on to force a cold reset so the SWD debug domain stays unpowered.

The peer board runs `firmware/peer_central` over USB UART. It connects to `SCI_DUT`, enables L2 encryption, switches to LE 2M PHY, negotiates a 60 µs frame space, and accepts UART commands (`status`, `interval <us>`, `traffic on|off`, `sleep <sec>`, `disconnect`, `connect`). Each data point averages 3.0 seconds of continuous 100 kSPS samples (about 300,000 samples), or 3.5 seconds for System ON Idle.

## Repository layout

```text
.
├── firmware/
│   ├── dut_peripheral/       # Low-power BLE SCI peripheral (no UART, logging, LEDs, or PWM)
│   └── peer_central/         # BLE SCI central controller and UART telemetry logger
├── scripts/
│   ├── run_sci_sweep.py      # Automated PPK2 Source Meter and peer UART sweep runner
│   ├── plot_sci_results.py   # Per-board power, charge, RTT, and waveform plots
│   ├── plot_voltage_compare.py # 1.8 V versus 3.3 V comparison plot
│   ├── plot_board_compare.py # Head-to-head LM20 versus L15 comparison plot
│   ├── export_excel.py       # Generates the 8-tab Excel workbook
│   └── ncs_env.sh            # Toolchain environment helper for west
├── results/
│   ├── SCI_Power_Test_Results.xlsx
│   ├── lm20_sci_power_summary.csv
│   ├── lm20_3v3_sci_power_summary.csv
│   ├── l15_sci_power_summary.csv
│   ├── l15_3v3_sci_power_summary.csv
│   └── waveforms_*/
└── docs/
    ├── LM20_SCI_POWER_RESULTS.md
    ├── LM20_VS_L15_SCI_POWER_RESULTS.md
    └── figures/
```

## Building and running

### Build firmware

Requires nRF Connect SDK v3.5.0-preview4 or newer with Zephyr 4.4+.

```bash
# nRF54LM20B DK as DUT, nRF54L15 DK as peer
west build -p always -b nrf54lm20dk/nrf54lm20b/cpuapp -d build/dut_lm20 firmware/dut_peripheral
west build -p always -b nrf54l15dk/nrf54l15/cpuapp   -d build/peer_l15 firmware/peer_central

# nRF54L15 DK as DUT, nRF54LM20B DK as peer
west build -p always -b nrf54l15dk/nrf54l15/cpuapp   -d build/dut_l15  firmware/dut_peripheral
west build -p always -b nrf54lm20dk/nrf54lm20b/cpuapp -d build/peer_lm20 firmware/peer_central
```

### Run the PPK2 sweep

Connect PPK2 `VOUT` and `GND` to the current-measurement header on the device under test in Source Meter mode, flash both boards, and run:

```bash
# 1.8 V sweep
uv run --with ppk2-api --with pyserial --with numpy \
  python3 scripts/run_sci_sweep.py --dut lm20 --tag lm20 --ppk2-port /dev/ttyACM5 --peer-port /dev/ttyACM1 --vdd-mv 1800

# 3.3 V sweep
uv run --with ppk2-api --with pyserial --with numpy \
  python3 scripts/run_sci_sweep.py --dut lm20 --tag lm20_3v3 --ppk2-port /dev/ttyACM5 --peer-port /dev/ttyACM1 --vdd-mv 3300

# Regenerate Excel workbook and plots
uv run --with openpyxl python3 scripts/export_excel.py
uv run --with matplotlib --with numpy python3 scripts/plot_board_compare.py
```

## Reports and data

- Excel workbook (8 tabs): [results/SCI_Power_Test_Results.xlsx](results/SCI_Power_Test_Results.xlsx)
- Head-to-head report: [docs/LM20_VS_L15_SCI_POWER_RESULTS.md](docs/LM20_VS_L15_SCI_POWER_RESULTS.md)
- nRF54LM20B report: [docs/LM20_SCI_POWER_RESULTS.md](docs/LM20_SCI_POWER_RESULTS.md)
