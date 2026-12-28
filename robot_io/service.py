import asyncio
import time

from .drive import DriveGuard, STOP


class RobotIO:
    def __init__(self, backend, telemetry, clock=time.monotonic):
        self.backend = backend
        self.telemetry = telemetry
        self.clock = clock
        self.guard = DriveGuard()
        self.lock = asyncio.Lock()

    async def execute(self, data):
        async with self.lock:
            command = data["command"]
            if not self.backend.ready:
                return None
            if command == "motors":
                if data["epoch"] != self.telemetry.epoch or not self.guard.accept(data, self.clock()):
                    return None
                arguments = {} if data["action"] in STOP else data["kwargs"]
                return await self.backend.execute(command, data["action"], arguments)
            if command in ("ping", "gps"):
                result = await self.backend.execute(command, "execute", {})
                if command == "gps":
                    await self.telemetry.record("gps", result)
                return result
            return None

    async def stop_if_expired(self, disconnected):
        if not self.guard.owner:
            return
        async with self.lock:
            if disconnected or self.clock() >= self.guard.until:
                self.guard.owner = None
                try:
                    await self.backend.execute("motors", "stop_all", {})
                except (OSError, asyncio.TimeoutError):
                    pass
