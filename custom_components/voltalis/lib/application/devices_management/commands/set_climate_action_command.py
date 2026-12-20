from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto
from custom_components.voltalis.lib.domain.devices_management.climates.climate_enum import ClimateActionEnum
from custom_components.voltalis.lib.domain.shared.custom_model import CustomModel


class SetClimateActionCommand(CustomModel):
    """Command to set climate action for a device."""

    device: DeviceDto
    action: ClimateActionEnum
