"""Optional MQTT ingestion of real readings.

The broker may start after the application: the client keeps trying in the
background, and ``status`` says whether it is connected.
"""

import json
import logging
import math
import time

from backend.data.generator import EQUIPMENT
from backend.data.lives import SIGNALS

logger = logging.getLogger(__name__)
status = {"available": False, "connected": False, "accepted": 0, "rejected": 0, "last_error": None}


def parse(payload):
    """A reading from a JSON message, or ValueError saying what is wrong."""
    message = json.loads(payload)
    if not isinstance(message, dict):
        raise ValueError("the message must be a JSON object")
    equipment_id = message.get("asset_id")
    if equipment_id not in EQUIPMENT:
        raise ValueError(f"unknown asset_id {equipment_id!r}")
    reading = {"equipment_id": equipment_id, "simulated": message.get("simulated") is True}
    for signal in SIGNALS:
        reading[signal] = _number(message.get(signal), signal)
    if all(reading[s] is None for s in SIGNALS):
        raise ValueError("no signal in the message")
    timestamp = _number(message.get("timestamp"), "timestamp")
    reading["timestamp"] = time.time() if timestamp is None else timestamp
    return reading


def _number(value, name):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a number")
    return float(value)


def start_ingestion(on_reading, broker, port, topic):
    """Connect in the background. Returns a function that stops the client."""
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        return lambda: None
    status["available"] = True

    def on_connect(client, userdata, flags, reason, properties):
        status["connected"] = not reason.is_failure
        if not reason.is_failure:
            client.subscribe(topic)

    def on_disconnect(client, userdata, flags, reason, properties):
        status["connected"] = False

    def on_message(client, userdata, message):
        try:
            reading = parse(message.payload)
        except ValueError as error:  # includes invalid JSON and invalid UTF-8
            status["rejected"] += 1
            status["last_error"] = str(error)
            logger.warning("MQTT message rejected: %s", error)
            return
        status["accepted"] += 1
        on_reading(reading)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.reconnect_delay_set(1, 60)
    client.connect_async(broker, port)
    client.loop_start()

    def stop():
        client.disconnect()
        client.loop_stop()

    return stop
