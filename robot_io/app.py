import asyncio
import os

import nats

from .backends.offline import OfflineBackend
from .backends.serial import SerialBackend
from .backends.unity import UnityBackend
from .bus import Bus
from .service import RobotIO
from .telemetry import Telemetry


def create_backend(mode, telemetry, bus):
    if mode == "hardware":
        return SerialBackend(telemetry, os.environ["ROBOT_SERIAL"], os.getenv("ROBOT_ENABLE_DRIVE") == "1")
    if mode == "simulation":
        return UnityBackend(telemetry, bus.frame, int(os.getenv("ROBOT_SIM_PORT", 5470)))
    if mode == "offline":
        return OfflineBackend()
    raise ValueError("Invalid ROBOT_MODE")


async def run():
    client = await nats.connect(os.environ["ROBOT_BUS_URL"], max_reconnect_attempts=-1)
    try:
        mode = os.getenv("ROBOT_MODE", "offline")
        bus = Bus(client, os.getenv("ROBOT_INSTANCE", "local"))
        telemetry = Telemetry(bus.publish)
        backend = create_backend(mode, telemetry, bus)
        service = RobotIO(backend, telemetry)
        task = asyncio.create_task(backend.run())
        gateway = asyncio.create_task(bus.serve(service, mode))
        try:
            await asyncio.wait((task, gateway), return_when=asyncio.FIRST_COMPLETED)
        finally:
            gateway.cancel()
            await asyncio.gather(gateway, return_exceptions=True)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        for job in (task, gateway):
            if not job.cancelled():
                job.result()
    finally:
        await client.close()
