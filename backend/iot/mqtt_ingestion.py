"""Optional MQTT ingestion service. Runs only if broker is reachable."""

import threading, json, time

def start_ingestion(on_reading):
    def run():
        try:
            import paho.mqtt.client as mqtt
            from backend.config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC
            client = mqtt.Client()

            def on_message(c, u, msg):
                try:
                    payload = json.loads(msg.payload.decode())
                    on_reading(payload)
                except Exception:
                    pass

            client.on_message = on_message
            client.connect(MQTT_BROKER, MQTT_PORT, 5)
            client.subscribe(MQTT_TOPIC)
            client.loop_forever()
        except Exception:
            # broker not available; silently skip
            pass

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t
