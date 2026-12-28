import asyncio
import json
import time


class Bus:
    def __init__(self, client, instance):
        self.client = client
        self.prefix = f"robot.{instance}.v1."

    async def publish(self, topic, data):
        if self.client.is_connected:
            await self.client.publish(self.prefix + topic, json.dumps(data).encode())

    async def frame(self, data):
        if self.client.is_connected:
            await self.client.publish(self.prefix + "sim.frame", data)

    async def serve(self, service, mode):
        async def handle(msg):
            try:
                result = await service.execute(json.loads(msg.data))
            except (KeyError, ValueError, TypeError, OSError, asyncio.TimeoutError):
                result = None
            await msg.respond(json.dumps({"result": result}).encode())

        subscription = await self.client.subscribe(self.prefix + "io.command", cb=handle)
        next_status = 0
        try:
            while True:
                await service.stop_if_expired(not self.client.is_connected)
                if time.monotonic() >= next_status:
                    state = dict(epoch=service.telemetry.epoch, mode=mode, ready=service.backend.ready)
                    await self.publish("io.state", state)
                    next_status = time.monotonic() + 0.5
                await asyncio.sleep(0.025)
        finally:
            await subscription.unsubscribe()
            await service.stop_if_expired(True)
