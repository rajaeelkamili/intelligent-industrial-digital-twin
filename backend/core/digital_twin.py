"""Digital twin state representation."""


class DigitalTwin:
    def __init__(self, equipment_id: str):
        self.equipment_id = equipment_id
        self.state = {}

    def update(self, readings: dict):
        self.state.update(readings)

    def snapshot(self) -> dict:
        return {"equipment_id": self.equipment_id, "state": self.state}
