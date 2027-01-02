from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, callback
from homeassistant.helpers import device_registry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.voltalis.apps.home_assistant.coordinators.base import BaseVoltalisCoordinator
from custom_components.voltalis.apps.home_assistant.entities.base_entities.voltalis_device_entity import (
    VoltalisDeviceEntity,
)
from custom_components.voltalis.apps.home_assistant.entities.config_entry_data import VoltalisConfigEntry
from custom_components.voltalis.const import DOMAIN
from custom_components.voltalis.lib.application.devices_management.dtos.device_dto import DeviceDto


@callback
def async_add_device_entities(
    *,
    entry: VoltalisConfigEntry,
    async_add_entities: AddEntitiesCallback,
    create_entities: Callable[[DeviceDto], Iterable[VoltalisDeviceEntity]],
    required_coordinator: BaseVoltalisCoordinator[dict[int, Any]] | None = None,
) -> None:
    """
    Add the entities of every device, then those of the devices added to the Voltalis account later.
    With required_coordinator, a device also waits for its data in this coordinator.
    """

    module = entry.runtime_data.voltalis_home_assistant_module
    device_coordinator = module.device_coordinator
    known_device_ids: set[int] = set()

    @callback
    def forget_deleted_device(event: Event[device_registry.EventDeviceRegistryUpdatedData]) -> None:
        """A device deleted by the user has to be added again if Voltalis returns it again (see can_remove_device)."""

        if event.data["action"] != "remove":
            return
        identifiers = {tuple(identifier) for identifier in event.data["device"]["identifiers"]}
        site_id = entry.runtime_data.site_id
        known_device_ids.difference_update(
            [device_id for device_id in known_device_ids if (DOMAIN, f"{site_id}_{device_id}") in identifiers]
        )

    @callback
    def add_new_devices() -> None:
        if entry.state not in (ConfigEntryState.SETUP_IN_PROGRESS, ConfigEntryState.LOADED):
            # A refresh can end while the platforms are unloaded
            return

        new_devices = [
            device
            for device in device_coordinator.data.values()
            if device.id not in known_device_ids
            and (required_coordinator is None or device.id in required_coordinator.data)
        ]
        if not new_devices:
            return

        known_device_ids.update(device.id for device in new_devices)
        entities = [entity for device in new_devices for entity in create_entities(device)]
        async_add_entities(entities)
        module.logger.info(
            "Added %s Voltalis device entities: %s", len(entities), [entity.unique_internal_name for entity in entities]
        )

    add_new_devices()
    entry.async_on_unload(
        module.hass.bus.async_listen(device_registry.EVENT_DEVICE_REGISTRY_UPDATED, forget_deleted_device)
    )
    # A missing device keeps its entities, unavailable: it can come back
    entry.async_on_unload(device_coordinator.async_add_listener(add_new_devices))
    if required_coordinator is not None:
        entry.async_on_unload(required_coordinator.async_add_listener(add_new_devices))
