#!/usr/bin/env python3
"""Generate a clean formatted Excel workbook (.xlsx) for BLE SCI PPK2 power measurements."""

import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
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


HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
SUBHEADER_FILL = PatternFill("solid", fgColor="D9E1F2")
ALT_FILL = PatternFill("solid", fgColor="F7F9FC")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="1F4E78")
BOLD_FONT = Font(name="Calibri", size=10, bold=True)
BODY_FONT = Font(name="Calibri", size=10)
THIN = Side(border_style="thin", color="D0D7DE")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def style_table(ws, start_row: int, end_row: int, num_cols: int):
    for c in range(1, num_cols + 1):
        cell = ws.cell(row=start_row, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[start_row].height = 26

    for r in range(start_row + 1, end_row + 1):
        fill = ALT_FILL if (r - start_row) % 2 == 0 else None
        for c in range(1, num_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.font = BODY_FONT
            cell.border = BORDER
            if fill:
                cell.fill = fill
            if c == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="right", vertical="center")

    for c in range(1, num_cols + 1):
        max_len = max(len(str(ws.cell(row=r, column=c).value or "")) for r in range(start_row, end_row + 1))
        ws.column_dimensions[get_column_letter(c)].width = min(max(max_len + 3, 11), 28)


def label_mode(row: dict) -> str:
    m = row["mode"]
    iv = row["interval_us"]
    if m == "system_on_idle":
        return "System ON Idle (Radio OFF)"
    if m == "adv_100ms":
        return "BLE Advertising (100 ms, 1M)"
    if m == "connected_idle":
        return f"Connected Idle — {iv} µs"
    if m == "connected_active_gatt":
        return f"Active GATT (20B WWR) — {iv} µs"
    return f"{m} ({iv} µs)"


def add_raw_sheet(wb: Workbook, title: str, subtitle: str, rows: list[dict]):
    ws = wb.create_sheet(title=title)
    ws["A1"] = subtitle
    ws["A1"].font = TITLE_FONT

    headers = [
        "Condition", "Interval (µs)", "VDD (V)", "PHY", "FSU (µs)",
        "Avg Current (µA)", "Avg Current (mA)", "Sleep Floor p10 (µA)",
        "Peak p99.9 (mA)", "Avg Power (mW)", "Charge / Event (µC)",
        "Net Radio Q/evt (µC)", "GATT RTT (µs)", "GATT Rate (pkt/s)",
        "TX OK", "TX Err", "Sample Rate (SPS)",
    ]
    start_row = 3
    for idx, h in enumerate(headers, 1):
        ws.cell(row=start_row, column=idx, value=h)

    for i, r in enumerate(rows, start=start_row + 1):
        vals = [
            label_mode(r), r["interval_us"], r["vdd_V"], r["phy"], r["fsu_us"],
            r["avg_uA"], r["avg_mA"], r["sleep_floor_p10_uA"],
            r["p99_9_mA"], r["avg_power_mW"], r["charge_per_event_uC"],
            r["net_charge_per_event_uC"], r["avg_rtt_us"], r["pkt_per_s"],
            r["tx_ok"], r["tx_err"], r["sample_rate_sps"],
        ]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=i, column=c, value=v)
            if c in (6, 8):
                cell.number_format = "#,##0.00"
            elif c in (7, 10, 11, 12):
                cell.number_format = "0.0000"
            elif c == 9:
                cell.number_format = "0.000"
            elif c == 3:
                cell.number_format = "0.0"
            elif c in (2, 5, 13, 15, 16):
                cell.number_format = "#,##0"
            elif c in (14, 17):
                cell.number_format = "#,##0.0"

    style_table(ws, start_row, start_row + len(rows), len(headers))
    ws.freeze_panes = "B4"


def add_voltage_compare_sheet(wb: Workbook, title: str, board_name: str, r18: list[dict], r33: list[dict]):
    ws = wb.create_sheet(title=title)
    ws["A1"] = f"{board_name} — BLE SCI 1.8 V vs 3.3 V Comparison (DCDC Active, LE 2M, FSU = 60 µs)"
    ws["A1"].font = TITLE_FONT

    headers = [
        "Condition", "Interval (µs)",
        "1.8 V Avg I (µA)", "3.3 V Avg I (µA)", "Current Reduction @ 3.3V",
        "1.8 V Avg P (mW)", "3.3 V Avg P (mW)", "Power Delta (3.3V vs 1.8V)",
        "1.8 V Q/evt (µC)", "3.3 V Q/evt (µC)",
        "1.8 V Floor p10 (µA)", "3.3 V Floor p10 (µA)",
        "GATT RTT (µs)", "GATT Rate (pkt/s)",
    ]
    start_row = 3
    for idx, h in enumerate(headers, 1):
        ws.cell(row=start_row, column=idx, value=h)

    for i, (a, b) in enumerate(zip(r18, r33), start=start_row + 1):
        i_drop = (b["avg_uA"] - a["avg_uA"]) / a["avg_uA"] if a["avg_uA"] else 0.0
        p_delta = (b["avg_power_mW"] - a["avg_power_mW"]) / a["avg_power_mW"] if a["avg_power_mW"] else 0.0
        vals = [
            label_mode(a), a["interval_us"],
            a["avg_uA"], b["avg_uA"], i_drop,
            a["avg_power_mW"], b["avg_power_mW"], p_delta,
            a["charge_per_event_uC"], b["charge_per_event_uC"],
            a["sleep_floor_p10_uA"], b["sleep_floor_p10_uA"],
            b["avg_rtt_us"], b["pkt_per_s"],
        ]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=i, column=c, value=v)
            if c in (3, 4, 11, 12):
                cell.number_format = "#,##0.00"
            elif c in (5, 8):
                cell.number_format = "+0.0%;-0.0%;0.0%"
            elif c in (6, 7, 9, 10):
                cell.number_format = "0.0000"
            elif c in (2, 13):
                cell.number_format = "#,##0"
            elif c == 14:
                cell.number_format = "#,##0.0"

    style_table(ws, start_row, start_row + len(r18), len(headers))
    ws.freeze_panes = "B4"


def add_board_compare_sheet(wb: Workbook, title: str, vdd_label: str, lm20: list[dict], l15: list[dict]):
    ws = wb.create_sheet(title=title)
    ws["A1"] = f"nRF54LM20B vs nRF54L15 — BLE SCI Comparison @ {vdd_label} (DCDC Active, LE 2M, FSU = 60 µs)"
    ws["A1"].font = TITLE_FONT

    headers = [
        "Condition", "Interval (µs)",
        "LM20 Avg I (µA)", "L15 Avg I (µA)", "L15 vs LM20 Current",
        "LM20 Avg P (mW)", "L15 Avg P (mW)", "L15 vs LM20 Power",
        "LM20 Q/evt (µC)", "L15 Q/evt (µC)",
        "LM20 Floor (µA)", "L15 Floor (µA)",
        "LM20 RTT (µs)", "L15 RTT (µs)",
    ]
    start_row = 3
    for idx, h in enumerate(headers, 1):
        ws.cell(row=start_row, column=idx, value=h)

    for i, (a, b) in enumerate(zip(lm20, l15), start=start_row + 1):
        di = (b["avg_uA"] - a["avg_uA"]) / a["avg_uA"] if a["avg_uA"] else 0.0
        dp = (b["avg_power_mW"] - a["avg_power_mW"]) / a["avg_power_mW"] if a["avg_power_mW"] else 0.0
        vals = [
            label_mode(a), a["interval_us"],
            a["avg_uA"], b["avg_uA"], di,
            a["avg_power_mW"], b["avg_power_mW"], dp,
            a["charge_per_event_uC"], b["charge_per_event_uC"],
            a["sleep_floor_p10_uA"], b["sleep_floor_p10_uA"],
            a["avg_rtt_us"], b["avg_rtt_us"],
        ]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=i, column=c, value=v)
            if c in (3, 4, 11, 12):
                cell.number_format = "#,##0.00"
            elif c in (5, 8):
                cell.number_format = "+0.0%;-0.0%;0.0%"
            elif c in (6, 7, 9, 10):
                cell.number_format = "0.0000"
            elif c in (2, 13, 14):
                cell.number_format = "#,##0"

    style_table(ws, start_row, start_row + len(lm20), len(headers))
    ws.freeze_panes = "B4"


def main():
    root = Path(__file__).resolve().parent.parent
    res = root / "results"

    lm20_18 = load_csv(res / "lm20_sci_power_summary.csv")
    lm20_33 = load_csv(res / "lm20_3v3_sci_power_summary.csv")
    l15_18 = load_csv(res / "l15_sci_power_summary.csv")
    l15_33 = load_csv(res / "l15_3v3_sci_power_summary.csv")

    wb = Workbook()
    # Remove default empty sheet
    wb.remove(wb.active)

    if lm20_18 and lm20_33:
        add_voltage_compare_sheet(wb, "LM20 1.8V vs 3.3V", "nRF54LM20B DK (PCA10184)", lm20_18, lm20_33)
    if l15_18 and l15_33:
        add_voltage_compare_sheet(wb, "L15 1.8V vs 3.3V", "nRF54L15 DK (PCA10156)", l15_18, l15_33)
    if lm20_18 and l15_18:
        add_board_compare_sheet(wb, "LM20 vs L15 (1.8V)", "1.8 V", lm20_18, l15_18)
    if lm20_33 and l15_33:
        add_board_compare_sheet(wb, "LM20 vs L15 (3.3V)", "3.3 V", lm20_33, l15_33)

    if lm20_18:
        add_raw_sheet(wb, "LM20 1.8V Raw", "nRF54LM20B DK — 1.8 V PPK2 Source Meter (100 kSPS)", lm20_18)
    if lm20_33:
        add_raw_sheet(wb, "LM20 3.3V Raw", "nRF54LM20B DK — 3.3 V PPK2 Source Meter (100 kSPS)", lm20_33)
    if l15_18:
        add_raw_sheet(wb, "L15 1.8V Raw", "nRF54L15 DK — 1.8 V PPK2 Source Meter (100 kSPS)", l15_18)
    if l15_33:
        add_raw_sheet(wb, "L15 3.3V Raw", "nRF54L15 DK — 3.3 V PPK2 Source Meter (100 kSPS)", l15_33)

    out = res / "SCI_Power_Test_Results.xlsx"
    wb.save(out)
    print(f"Saved Excel workbook: {out} (sheets: {wb.sheetnames})")


if __name__ == "__main__":
    main()
