"""InfluxDB client helper (stub)."""

from backend.config import INFLUX_URL, INFLUX_TOKEN, INFLUX_ORG, INFLUX_BUCKET


def create_client():
    from influxdb_client import InfluxDBClient

    return InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)


def bucket():
    return INFLUX_BUCKET
