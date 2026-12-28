import asyncio


class OfflineBackend:
    ready = False

    async def run(self):
        await asyncio.Event().wait()

    async def execute(self, command, action, kwargs):
        return None
