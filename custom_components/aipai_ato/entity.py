"""Base entity for AIPAI Smart ATO."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AipaiAtoCoordinator


class AipaiEntity(CoordinatorEntity[AipaiAtoCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: AipaiAtoCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.serial}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.serial)},
            name="AIPAI Smart ATO",
            manufacturer="AIPAI / DOSEEN",
            model="Smart ATO (W01)",
            serial_number=coordinator.serial,
        )

    def _get(self, key: str):
        return (self.coordinator.data or {}).get(key)
