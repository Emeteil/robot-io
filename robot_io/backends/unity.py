import asyncio
import base64
import json
import struct
import uuid


class UnityBackend:
    def __init__(self, telemetry, publish_frame, port):
        self.telemetry = telemetry
        self.publish_frame = publish_frame
        self.port = port
        self.writer = None
        self.pending = {}

    @property
    def ready(self):
        return self.writer is not None

    async def run(self):
        async with await asyncio.start_server(self.connect, "127.0.0.1", self.port) as server:
            try:
                await server.serve_forever()
            finally:
                if self.writer:
                    self.writer.close()

    async def send(self, data):
        body = json.dumps(data).encode()
        self.writer.write(struct.pack(">I", len(body)) + body)
        await self.writer.drain()

    async def connect(self, reader, writer):
        if self.writer:
            writer.close()
            return
        self.writer = writer
        self.telemetry.reset()
        try:
            await self.send({"type": "subscribe", "sensor": "millis"})
            while True:
                (size,) = struct.unpack(">I", await reader.readexactly(4))
                if not 0 < size <= 1000000:
                    break
                msg = json.loads(await reader.readexactly(size))
                future = self.pending.get(msg.get("request_id"))
                if future and not future.done():
                    future.set_result(msg.get("result"))
                elif msg.get("type") == "subscription_data":
                    await self.telemetry.record(msg["sensor"], msg["data"])
                elif msg.get("type") == "frame":
                    await self.publish_frame(base64.b64decode(msg["data"]))
        except (ValueError, KeyError, ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            self.writer = None
            self.telemetry.reset()
            writer.close()
            for future in self.pending.values():
                if not future.done():
                    future.set_result(None)

    async def execute(self, command, action, kwargs):
        if not self.writer:
            return None
        key = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self.pending[key] = future
        try:
            await self.send(
                dict(type="command", request_id=key, command=command, action=action, kwargs=kwargs)
            )
            return await asyncio.wait_for(future, 0.2)
        finally:
            self.pending.pop(key, None)
