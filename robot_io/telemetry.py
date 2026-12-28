import time
import uuid


class Telemetry:
    def __init__(self, publish):
        self.publish = publish
        self.reset()

    def reset(self):
        self.epoch = uuid.uuid4().hex
        self.samples = {}

    def fresh(self, name, age):
        sample = self.samples.get(name)
        return bool(sample and time.monotonic() - sample["captured"] <= age)

    async def record(self, name, value):
        if name not in ("millis", "distance", "magnetometer", "gps") or value is None:
            return
        data = dict(epoch=self.epoch, value=value, captured=time.monotonic())
        self.samples[name] = data
        await self.publish("io.sensor." + name, data)
