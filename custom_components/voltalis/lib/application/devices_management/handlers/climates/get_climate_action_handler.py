from custom_components.voltalis.lib.application.devices_management.queries.get_climate_action_query import (
    GetClimateActionQuery,
)
from custom_components.voltalis.lib.domain.devices_management.climates.climate_enum import ClimateActionEnum
from custom_components.voltalis.lib.domain.devices_management.devices.device_enum import DeviceModeEnum


class GetClimateActionHandler:
    """Handler to get the current action of a climate device."""

    def handle(self, query: GetClimateActionQuery) -> ClimateActionEnum:
        """Handle the query to get the current action of a climate device."""

        # Check if device is off
        if query.is_on is False:
            return ClimateActionEnum.OFF

        if query.mode == DeviceModeEnum.AWAY:
            return ClimateActionEnum.IDLE

        return ClimateActionEnum.HEATING
