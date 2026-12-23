import os
from dotenv import load_dotenv

load_dotenv()

API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))

MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "industrial/sensors/#")

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "industrial-events")

INFLUX_URL = os.getenv("INFLUX_URL", "http://localhost:8086")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "dev-token")
INFLUX_ORG = os.getenv("INFLUX_ORG", "industrial")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "sensors")

# Retention / storage
NEXUS_STORE_BACKEND = os.getenv("NEXUS_STORE_BACKEND", "memory").lower()
NEXUS_STORE_MAXLEN = int(os.getenv("NEXUS_STORE_MAXLEN", "20000"))

# Event streaming
NEXUS_EVENT_BUS = os.getenv("NEXUS_EVENT_BUS", "memory").lower()

# Simulated sensor defects (0 = clean readings)
NEXUS_SIM_FAULT_RATE = float(os.getenv("NEXUS_SIM_FAULT_RATE", "0"))

