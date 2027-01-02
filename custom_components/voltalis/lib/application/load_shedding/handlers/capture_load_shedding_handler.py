from custom_components.voltalis.lib.domain.shared.providers.voltalis_provider import VoltalisProvider


class CaptureLoadSheddingHandler:
    """Temporary (issue 97): handler to log the raw Voltalis data. It does not stop the load shedding."""

    def __init__(self, *, voltalis_provider: VoltalisProvider):
        self.__voltalis_provider = voltalis_provider

    async def handle(self) -> None:
        """Log the raw Voltalis data at debug level."""

        await self.__voltalis_provider.capture_load_shedding()
