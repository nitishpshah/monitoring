#!/usr/bin/env python3
import json
import subprocess
import time
import logging
from typing import Dict, Any
from prometheus_client import Gauge, start_http_server
from dataclasses import dataclass, field

# ------------------------------
# 1. Structured classes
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
                if isinstance(metrics, dict):
                    for key, value in metrics.items():
                        try:
                            val = float(value)
                        except (TypeError, ValueError):
                            continue
                        if "temp" in key:
                            reading.temps[key] = val
                        elif "fan" in key:
                            reading.fans[key] = val
                        elif "in" in key or "volt" in key:
                            reading.voltages[key] = val
                chip.readings[label] = reading
            host.chips[chip_name] = chip
        return host

# ------------------------------
# 2. Define Prometheus gauges
# ------------------------------
# Single gauge for each metric type, with labels
gauge_temp = Gauge(
    "host_sensor_temperature_celsius",
    "Temperature in Celsius",
    ["chip", "label", "sensor"]
)
gauge_fan = Gauge(
    "host_sensor_fan_rpm",
    "Fan speed in RPM",
    ["chip", "label", "sensor"]
)
gauge_voltage = Gauge(
    "host_sensor_voltage_volts",
    "Voltage in Volts",
    ["chip", "label", "sensor"]
)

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
                for sensor_name, value in reading.temps.items():
                    gauge_temp.labels(chip=chip_name, label=label, sensor=sensor_name).set(value)
                for sensor_name, value in reading.fans.items():
                    gauge_fan.labels(chip=chip_name, label=label, sensor=sensor_name).set(value)
                for sensor_name, value in reading.voltages.items():
                    gauge_voltage.labels(chip=chip_name, label=label, sensor=sensor_name).set(value)

        # update gauges...
    except subprocess.CalledProcessError as e:
        logging.exception("sensors command failed:", e)
    except json.JSONDecodeError as e:
        logging.exception("Failed to parse JSON:", e)
    except Exception as e:
        logging.exception(f"Error updating metrics: {e}")

# ------------------------------
# 4. Main loop
# ------------------------------

if __name__ == "__main__":
    start_http_server(8001)
    while True:
        update_metrics()
        time.sleep(5)

