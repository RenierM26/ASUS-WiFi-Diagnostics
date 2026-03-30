"""Data coordinator for ASUS WiFi Diagnostics."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_CLIENT_LOAD_THRESHOLD,
    CONF_DEVICES,
    CONF_HIDE_DOWN_RADIOS,
    CONF_INTERFERENCE_THRESHOLD,
    CONF_SCAN_INTERVAL_MINUTES,
    CONF_UTILIZATION_THRESHOLD,
    DEFAULT_CLIENT_LOAD_THRESHOLD,
    DEFAULT_HIDE_DOWN_RADIOS,
    DEFAULT_INTERFERENCE_THRESHOLD,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DEFAULT_UTILIZATION_THRESHOLD,
)
from .lib import collect_all, parse_device_dicts

_LOGGER = logging.getLogger(__name__)


class AsusWifiDiagCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinate ASUS WiFi diagnostic data collection."""

    def __init__(
        self, hass: HomeAssistant, entry_data: dict[str, Any], options: dict[str, Any]
    ) -> None:
        """Initialize the coordinator."""
        scan_minutes = int(
            options.get(CONF_SCAN_INTERVAL_MINUTES, DEFAULT_SCAN_INTERVAL_MINUTES)
        )
        super().__init__(
            hass,
            _LOGGER,
            name="ASUS WiFi Diagnostics",
            update_interval=timedelta(minutes=scan_minutes),
        )
        device_dicts = list(options.get(CONF_DEVICES, entry_data.get(CONF_DEVICES, [])))
        self.hosts = parse_device_dicts(device_dicts)
        self.hide_down_radios = bool(
            options.get(CONF_HIDE_DOWN_RADIOS, DEFAULT_HIDE_DOWN_RADIOS)
        )
        self.utilization_threshold = int(
            options.get(CONF_UTILIZATION_THRESHOLD, DEFAULT_UTILIZATION_THRESHOLD)
        )
        self.interference_threshold = int(
            options.get(CONF_INTERFERENCE_THRESHOLD, DEFAULT_INTERFERENCE_THRESHOLD)
        )
        self.client_load_threshold = int(
            options.get(CONF_CLIENT_LOAD_THRESHOLD, DEFAULT_CLIENT_LOAD_THRESHOLD)
        )
        self.tracked_radio_ids: set[str] = set()

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the latest device and radio diagnostics."""
        data = await collect_all(self.hosts)
        radios = data.get("radios", [])

        for radio in radios:
            radio_id = str(radio.get("radio_id", ""))
            radio_up = bool(radio.get("radio_up", False))
            if not radio_id:
                continue
            if not self.hide_down_radios or radio_up or radio_id in self.tracked_radio_ids:
                self.tracked_radio_ids.add(radio_id)

        return {
            "devices": data.get("devices", {}),
            "radios": {radio["radio_id"]: radio for radio in radios},
        }
