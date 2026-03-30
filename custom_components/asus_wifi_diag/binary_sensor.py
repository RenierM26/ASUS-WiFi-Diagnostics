"""Binary sensor platform for ASUS WiFi Diagnostics issue highlighting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import COORDINATOR, DOMAIN
from .coordinator import AsusWifiDiagCoordinator


@dataclass(frozen=True, kw_only=True)
class AsusWifiDiagBinarySensorDescription(BinarySensorEntityDescription):
    """Describe an ASUS WiFi diagnostics binary sensor."""


BINARY_SENSORS: tuple[AsusWifiDiagBinarySensorDescription, ...] = (
    AsusWifiDiagBinarySensorDescription(
        key="radio_down",
        name="Radio Down",
        translation_key="radio_down",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagBinarySensorDescription(
        key="high_utilization",
        name="High Utilization",
        translation_key="high_utilization",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagBinarySensorDescription(
        key="high_interference",
        name="High Interference",
        translation_key="high_interference",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagBinarySensorDescription(
        key="high_client_load",
        name="High Client Load",
        translation_key="high_client_load",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    AsusWifiDiagBinarySensorDescription(
        key="wifi_issue",
        name="WiFi Issue",
        translation_key="wifi_issue",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ASUS WiFi Diagnostics binary sensors from a config entry."""
    coordinator: AsusWifiDiagCoordinator = hass.data[DOMAIN][entry.entry_id][COORDINATOR]

    entities: list[BinarySensorEntity] = []

    for host, device in coordinator.data.get("devices", {}).items():
        entities.append(AsusWifiDiagApIssueBinarySensor(coordinator, host, device))

    for radio_id, radio in coordinator.data.get("radios", {}).items():
        if coordinator.hide_down_radios and radio_id not in coordinator.tracked_radio_ids:
            continue
        entities.extend(
            AsusWifiDiagBinarySensor(coordinator, description, radio_id, radio)
            for description in BINARY_SENSORS
        )
    async_add_entities(entities)


class AsusWifiDiagBinarySensor(
    CoordinatorEntity[AsusWifiDiagCoordinator], BinarySensorEntity
):
    """Representation of an ASUS WiFi diagnostics issue binary sensor."""

    entity_description: AsusWifiDiagBinarySensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AsusWifiDiagCoordinator,
        description: AsusWifiDiagBinarySensorDescription,
        radio_id: str,
        radio: dict[str, Any],
    ) -> None:
        """Initialize the binary sensor entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._radio_id = radio_id
        self._host = str(radio.get("host", ""))
        self._band = str(radio.get("band", ""))
        self._ap_name = str(radio.get("ap_name", radio_id))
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
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra context for this issue sensor."""
        radio = self.coordinator.data.get("radios", {}).get(self._radio_id, {})
        return {
            "host": self._host,
            "band": self._band,
            "iface": radio.get("iface"),
            "ssid": radio.get("ssid"),
            "radio_up": radio.get("radio_up"),
            "qbss_percent": radio.get("qbss_percent"),
            "air_use_percent": radio.get("air_use_percent"),
            "cca_interf_percent": radio.get("cca_interf_percent"),
            "client_count": radio.get("client_count"),
        }

    @property
    def is_on(self) -> bool:
        """Return the current issue state."""
        radio = self.coordinator.data.get("radios", {}).get(self._radio_id, {})
        return _radio_issue_present(
            radio,
            self.coordinator.utilization_threshold,
            self.coordinator.interference_threshold,
            self.coordinator.client_load_threshold,
            self.entity_description.key,
        )


class AsusWifiDiagApIssueBinarySensor(
    CoordinatorEntity[AsusWifiDiagCoordinator], BinarySensorEntity
):
    """Representation of an AP-level aggregate WiFi issue sensor."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "ap_wifi_issue"

    def __init__(
        self, coordinator: AsusWifiDiagCoordinator, host: str, device: dict[str, Any]
    ) -> None:
        """Initialize the AP-level issue sensor."""
        super().__init__(coordinator)
        self._host = host
        self._ap_name = str(device.get("name") or host)
        self._attr_unique_id = f"{host}_ap_wifi_issue"
        self._attr_name = "WiFi Issue Present"

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info for the AP summary entity."""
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
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return aggregate issue context for the AP."""
        affected_radios: list[str] = []
        issue_types: set[str] = set()

        for radio_id, radio in self.coordinator.data.get("radios", {}).items():
            if radio.get("host") != self._host:
                continue
            if radio_id not in self.coordinator.tracked_radio_ids:
                continue
            band = str(radio.get("band") or radio_id)
            if _radio_issue_present(
                radio,
                self.coordinator.utilization_threshold,
                self.coordinator.interference_threshold,
                self.coordinator.client_load_threshold,
                "radio_down",
            ):
                affected_radios.append(band)
                issue_types.add("radio_down")
            if _radio_issue_present(
                radio,
                self.coordinator.utilization_threshold,
                self.coordinator.interference_threshold,
                self.coordinator.client_load_threshold,
                "high_utilization",
            ):
                affected_radios.append(band)
                issue_types.add("high_utilization")
            if _radio_issue_present(
                radio,
                self.coordinator.utilization_threshold,
                self.coordinator.interference_threshold,
                self.coordinator.client_load_threshold,
                "high_interference",
            ):
                affected_radios.append(band)
                issue_types.add("high_interference")
            if _radio_issue_present(
                radio,
                self.coordinator.utilization_threshold,
                self.coordinator.interference_threshold,
                self.coordinator.client_load_threshold,
                "high_client_load",
            ):
                affected_radios.append(band)
                issue_types.add("high_client_load")

        return {
            "affected_radios": sorted(set(affected_radios)),
            "issue_types": sorted(issue_types),
            "issue_count": len(issue_types),
        }

    @property
    def is_on(self) -> bool:
        """Return whether any tracked radio on this AP currently has an issue."""
        for radio_id, radio in self.coordinator.data.get("radios", {}).items():
            if radio.get("host") != self._host:
                continue
            if radio_id not in self.coordinator.tracked_radio_ids:
                continue
            if _radio_issue_present(
                radio,
                self.coordinator.utilization_threshold,
                self.coordinator.interference_threshold,
                self.coordinator.client_load_threshold,
                "wifi_issue",
            ):
                return True
        return False


def _radio_issue_present(
    radio: dict[str, Any],
    utilization_threshold: int,
    interference_threshold: int,
    client_load_threshold: int,
    key: str,
) -> bool:
    """Evaluate whether a radio meets the requested issue condition."""
    radio_up = bool(radio.get("radio_up", False))
    qbss = _as_float(radio.get("qbss_percent"))
    air_use = _as_float(radio.get("air_use_percent"))
    interf = _as_float(radio.get("cca_interf_percent"))
    clients = _as_float(radio.get("client_count"))

    if key == "radio_down":
        return not radio_up
    if key == "high_utilization":
        return (qbss is not None and qbss >= utilization_threshold) or (
            air_use is not None and air_use >= utilization_threshold
        )
    if key == "high_interference":
        return interf is not None and interf >= interference_threshold
    if key == "high_client_load":
        return clients is not None and clients >= client_load_threshold
    if key == "wifi_issue":
        return (
            (not radio_up)
            or (qbss is not None and qbss >= utilization_threshold)
            or (air_use is not None and air_use >= utilization_threshold)
            or (interf is not None and interf >= interference_threshold)
            or (clients is not None and clients >= client_load_threshold)
        )
    return False


def _as_float(value: Any) -> float | None:
    """Normalize a potential numeric state to float."""
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
