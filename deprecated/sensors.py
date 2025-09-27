#!/usr/bin/env python3
import json
import subprocess
import time
import logging
from typing import Dict, Any
from prometheus_client import Gauge, start_http_server
from dataclasses import dataclass, field

# ------------------------------
# 1. Define structured classes
# ------------------------------

@dataclass
class SensorReading:
    temps: Dict[str, float] = field(default_factory=dict)
    fans: Dict[str, float] = field(default_factory=dict)
    voltages: Dict[str, float] = field(default_factory=dict)

@dataclass
class ChipSensors:
    chip_name: str
    readings: Dict[str, SensorReading] = field(default_factory=dict)

@dataclass
class HostSensors:
    chips: Dict[str, ChipSensors] = field(default_factory=dict)

    @staticmethod
    def from_json(data: Dict[str, Any]) -> 'HostSensors':
        host = HostSensors()
        for chip_name, chip_data in data.items():
            chip = ChipSensors(chip_name=chip_name)
            for label, metrics in chip_data.items():
                reading = SensorReading()
                
                # Ensure metrics is a dictionary
                if isinstance(metrics, dict):
                    for key, value in metrics.items():
                        try:
                            val = float(value)  # convert if numeric
                        except (TypeError, ValueError):
                            continue  # skip non-numeric values
                        if "temp" in key:
                            reading.temps[key] = val
                        elif "fan" in key:
                            reading.fans[key] = val
                        elif "in" in key or "volt" in key:
                            reading.voltages[key] = val
                else:
                    # Sometimes metrics is a string or N/A, ignore it
                    continue

                chip.readings[label] = reading
            host.chips[chip_name] = chip
        return host


# ------------------------------
# 2. Define Prometheus gauges
# ------------------------------

gauges_temps: Dict[str, Gauge] = {}
gauges_fans: Dict[str, Gauge] = {}
gauges_voltages: Dict[str, Gauge] = {}

# ------------------------------
# 3. Update metrics function
# ------------------------------

def update_metrics():
    try:
        result = subprocess.run(["sensors", "-j"], capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        host_sensors = HostSensors.from_json(data)

        for chip_name, chip in host_sensors.chips.items():
            for label, reading in chip.readings.items():
                # Temperatures
                for temp_key, temp_val in reading.temps.items():
                    g_key = f"{chip_name}_{label}_{temp_key}".replace(" ", "_")
                    if g_key not in gauges_temps:
                        gauges_temps[g_key] = Gauge(g_key, f"{chip_name} {label} {temp_key} temp")
                    gauges_temps[g_key].set(temp_val)

                # Fans
                for fan_key, fan_val in reading.fans.items():
                    g_key = f"{chip_name}_{label}_{fan_key}".replace(" ", "_")
                    if g_key not in gauges_fans:
                        gauges_fans[g_key] = Gauge(g_key, f"{chip_name} {label} {fan_key} fan")
                    gauges_fans[g_key].set(fan_val)

                # Voltages
                for volt_key, volt_val in reading.voltages.items():
                    g_key = f"{chip_name}_{label}_{volt_key}".replace(" ", "_")
                    if g_key not in gauges_voltages:
                        gauges_voltages[g_key] = Gauge(g_key, f"{chip_name} {label} {volt_key} voltage")
                    gauges_voltages[g_key].set(volt_val)

    except Exception as e:
        logging.exception(f"Error reading sensors: {e}")

# ------------------------------
# 4. Main loop
# ------------------------------

if __name__ == "__main__":
    start_http_server(8001)
    while True:
        update_metrics()
        time.sleep(30)

