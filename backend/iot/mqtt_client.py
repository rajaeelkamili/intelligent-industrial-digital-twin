"""MQTT client for IoT sensor ingestion (stub)."""

from backend.config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC


def create_client(on_message=None):
    import paho.mqtt.client as mqtt

    client = mqtt.Client()
    if on_message:
        client.on_message = on_message
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.subscribe(MQTT_TOPIC)
    return client
