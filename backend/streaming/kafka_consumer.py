"""Kafka consumer for industrial event streaming (stub)."""

from backend.config import KAFKA_BOOTSTRAP_SERVERS, KAFKA_TOPIC


def create_consumer():
    from kafka import KafkaConsumer

    return KafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
        auto_offset_reset="latest",
        enable_auto_commit=True,
    )
