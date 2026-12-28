import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial

import com_link_rt as rt

from ..drive import STOP


class SerialBackend:
    def __init__(self, telemetry, port, enable_drive):
        self.telemetry = telemetry
        self.port = port
        self.enable_drive = enable_drive
        self.connection = None
        self.commands = {}
        self.executor = ThreadPoolExecutor(max_workers=1)

    @property
    def ready(self):
        return bool(self.commands)

    async def worker(self, fn, *args, **kwargs):
        return await asyncio.get_running_loop().run_in_executor(self.executor, partial(fn, *args, **kwargs))

    def open_serial(self, loop):
        connection = rt.ComLinkConnection(self.port)
        self.connection = connection
        connection.connect()
        if rt.PingCommand(connection).execute() is None or not rt.VersionCommand(connection).execute():
            raise OSError("MCU probe failed")
        commands = {
            "motors": rt.MotorsCommand(connection),
            "gps": rt.GpsCommand(connection),
            "ping": rt.PingCommand(connection),
        }
        if not commands["motors"].stop_all():
            raise OSError("MCU stop not acknowledged")
        epoch = self.telemetry.epoch

        def receive(name, value):
            if epoch == self.telemetry.epoch:
                asyncio.create_task(self.telemetry.record(name, value))

        for name, cls in (
            ("millis", rt.MillisCommand),
            ("distance", rt.DistanceCommand),
            ("magnetometer", rt.MagnetometerCommand),
        ):
            commands[name] = cls(connection)
            commands[name].subscribe(
                lambda value, sensor=name: loop.call_soon_threadsafe(receive, sensor, value)
            )
        return commands

    async def run(self):
        try:
            await self.reconnect()
        finally:
            self.executor.shutdown(wait=True, cancel_futures=True)

    async def reconnect(self):
        loop = asyncio.get_running_loop()
        while True:
            try:
                self.commands = await self.worker(self.open_serial, loop)
                while True:
                    await asyncio.sleep(2)
                    if not all(
                        self.telemetry.fresh(key, 2) for key in ("millis", "distance", "magnetometer")
                    ):
                        raise OSError("telemetry expired")
                    if not self.telemetry.fresh("gps", 5):
                        await self.telemetry.record("gps", await self.execute("gps", "execute", {}))
            except Exception as error:
                print("Serial unavailable", type(error).__name__, flush=True)
            finally:
                self.commands = {}
                self.telemetry.reset()
                if self.connection:
                    try:
                        await self.worker(self.connection.disconnect)
                    except OSError:
                        pass
                    self.connection = None
            await asyncio.sleep(2)

    async def execute(self, command, action, kwargs):
        if command not in self.commands:
            return None
        if command == "motors":
            if action not in STOP and not self.enable_drive:
                return None
            return await self.worker(getattr(self.commands[command], action), timeout=0.15, **kwargs)
        return await self.worker(self.commands[command].execute, timeout=0.2)
