import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from robot_io.service import RobotIO
from robot_io.telemetry import Telemetry


def test_expiration_and_backend_change():
    async def run():
        now = 1
        backend = SimpleNamespace(ready=True, execute=AsyncMock(return_value=True))
        telemetry = Telemetry(AsyncMock())
        service = RobotIO(backend, telemetry, clock=lambda: now)
        request = dict(
            command="motors",
            epoch=telemetry.epoch,
            action="move_forward",
            kwargs={"speed": 150},
            owner="lab",
            sent=1,
        )
        assert await service.execute(request)
        now = 1.4
        await service.stop_if_expired(False)
        backend.execute.assert_awaited_with("motors", "stop_all", {})
        telemetry.reset()
        assert await service.execute(dict(request, sent=now)) is None
        backend.ready = False
        assert await service.execute({"command": "ping"}) is None

    asyncio.run(run())
