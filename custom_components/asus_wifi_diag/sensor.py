"""Sensor platform for ASUS WiFi Diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import COORDINATOR, DOMAIN
from .coordinator import AsusWifiDiagCoordinator


@dataclass(frozen=True, kw_only=True)
class AsusWifiDiagSensorDescription(SensorEntityDescription):
    """Describe an ASUS WiFi diagnostics sensor."""

    value_key: str
    ap_level: bool = False


SENSORS: tuple[AsusWifiDiagSensorDescription, ...] = (
    AsusWifiDiagSensorDescription(
        key="channel",
        name="Channel",
        value_key="channel",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagSensorDescription(
        key="noise_dbm",
        name="Noise",
        value_key="noise_dbm",
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagSensorDescription(
        key="qbss_percent",
        name="QBSS Utilization",
        value_key="qbss_percent",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagSensorDescription(
        key="client_count",
        name="Client Count",
        value_key="client_count",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagSensorDescription(
        key="air_use_percent",
        name="Airtime Use",
        value_key="air_use_percent",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagSensorDescription(
        key="data_mbps",
        name="Data Rate",
        value_key="data_mbps",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AsusWifiDiagSensorDescription(
        key="cca_score",
        name="CCA Score",
        value_key="cca_score",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AsusWifiDiagSensorDescription(
        key="cca_ibss_percent",
        name="CCA Own BSS",
        value_key="cca_ibss_percent",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AsusWifiDiagSensorDescription(
        key="cca_obss_percent",
        name="CCA Other BSS",
        value_key="cca_obss_percent",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AsusWifiDiagSensorDescription(
        key="cca_interf_percent",
        name="CCA Interference",
        value_key="cca_interf_percent",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagSensorDescription(
        key="txpwr_target_max",
        name="TX Power Target Max",
        value_key="txpwr_target_max",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    AsusWifiDiagSensorDescription(
        key="location_code",
        name="Location Code",
        value_key="location_code",
        ap_level=True,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ASUS WiFi Diagnostics sensors from a config entry."""
    coordinator: AsusWifiDiagCoordinator = hass.data[DOMAIN][entry.entry_id][COORDINATOR]

    entities: list[SensorEntity] = []

    ap_descriptions = [description for description in SENSORS if description.ap_level]
    radio_descriptions = [description for description in SENSORS if not description.ap_level]

    for host, device in coordinator.data.get("devices", {}).items():
        entities.extend(
            AsusWifiDiagApSensor(coordinator, description, host, device)
            for description in ap_descriptions
        )

    for radio_id, radio in coordinator.data.get("radios", {}).items():
        if coordinator.hide_down_radios and radio.get("radio_id") not in coordinator.tracked_radio_ids:
            continue
        entities.extend(
            AsusWifiDiagSensor(coordinator, description, radio_id, radio)
            for description in radio_descriptions
        )
    async_add_entities(entities)


class AsusWifiDiagSensor(CoordinatorEntity[AsusWifiDiagCoordinator], SensorEntity):
    """Representation of an ASUS WiFi diagnostics sensor."""

    entity_description: AsusWifiDiagSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AsusWifiDiagCoordinator,
        description: AsusWifiDiagSensorDescription,
        radio_id: str,
        radio: dict[str, Any],
    ) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._radio_id = radio_id
        self._host = str(radio.get("host", ""))
        self._ap_name = str(radio.get("ap_name", radio_id))
        self._band = str(radio.get("band", ""))
        self._attr_unique_id = f"{radio_id}_{description.key}"
        self._attr_name = f"{self._band} {description.name}".strip()

    @property
    def device_info(self) -> DeviceInfo:
        """Return the parent device info for this radio entity."""
        device = self.coordinator.data.get("devices", {}).get(self._host, {})
        info = DeviceInfo(
            identifiers={(DOMAIN, self._host)},
            name=str(device.get("name") or self._ap_name),
            manufacturer=str(device.get("manufacturer") or "ASUS"),
            model=str(device.get("model") or self._ap_name),
            model_id=device.get("model_id"),
            serial_number=device.get("serial_number"),
        )
        if device.get("firmware"):
            info["sw_version"] = str(device["firmware"])
        return info

    @property
    def native_value(self) -> Any:
        """Return the current sensor value."""
        radio = self.coordinator.data.get("radios", {}).get(self._radio_id, {})
        value = radio.get(self.entity_description.value_key)
        if value in ("", None):
            return None
        return value


class AsusWifiDiagApSensor(CoordinatorEntity[AsusWifiDiagCoordinator], SensorEntity):
    """Representation of an AP-level ASUS WiFi diagnostics sensor."""

    entity_description: AsusWifiDiagSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AsusWifiDiagCoordinator,
        description: AsusWifiDiagSensorDescription,
        host: str,
        device: dict[str, Any],
    ) -> None:
        """Initialize the AP-level sensor entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._host = host
        self._ap_name = str(device.get("name") or host)
        self._attr_unique_id = f"{host}_{description.key}"
        self._attr_name = description.name

    @property
    def device_info(self) -> DeviceInfo:
        """Return the parent device info for this AP entity."""
        device = self.coordinator.data.get("devices", {}).get(self._host, {})
        info = DeviceInfo(
            identifiers={(DOMAIN, self._host)},
            name=str(device.get("name") or self._ap_name),
            manufacturer=str(device.get("manufacturer") or "ASUS"),
            model=str(device.get("model") or self._ap_name),
            model_id=device.get("model_id"),
            serial_number=device.get("serial_number"),
        )
        if device.get("firmware"):
            info["sw_version"] = str(device["firmware"])
        return info

    @property
    def native_value(self) -> Any:
        """Return the current AP-level sensor value."""
        device = self.coordinator.data.get("devices", {}).get(self._host, {})
        value = device.get(self.entity_description.value_key)
        if value in ("", None):
            return None
        return value
