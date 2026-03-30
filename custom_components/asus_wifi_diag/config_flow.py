"""Config flow for ASUS WiFi Diagnostics."""

from __future__ import annotations

from typing import Any

import asyncssh
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult

from .const import (
    CONF_ACTION,
    CONF_CLIENT_LOAD_THRESHOLD,
    CONF_DEVICE_KEY,
    CONF_DEVICES,
    CONF_HIDE_DOWN_RADIOS,
    CONF_HOST,
    CONF_INTERFERENCE_THRESHOLD,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL_MINUTES,
    CONF_USERNAME,
    CONF_UTILIZATION_THRESHOLD,
    DEFAULT_CLIENT_LOAD_THRESHOLD,
    DEFAULT_HIDE_DOWN_RADIOS,
    DEFAULT_INTERFERENCE_THRESHOLD,
    DEFAULT_SCAN_INTERVAL_MINUTES,
    DEFAULT_UTILIZATION_THRESHOLD,
    DOMAIN,
)
from .lib import HostTarget, host_targets_to_dicts, parse_device_dicts, validate_host

ACTION_ADD_DEVICE = "add_device"
ACTION_EDIT_DEVICE = "edit_device"
ACTION_REMOVE_DEVICE = "remove_device"
ACTION_GENERAL_SETTINGS = "general_settings"


class AsusWifiDiagConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ASUS WiFi Diagnostics."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            device = HostTarget(
                ap_name=user_input[CONF_NAME],
                host=user_input[CONF_HOST],
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )
            try:
                await validate_host(device)
            except PermissionError:
                errors["base"] = "invalid_auth"
            except (TimeoutError, OSError, asyncssh.Error):
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(DOMAIN)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="ASUS WiFi Diagnostics",
                    data={CONF_DEVICES: host_targets_to_dicts([device])},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=(user_input or {}).get(CONF_NAME, "")): str,
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
                vol.Required(CONF_USERNAME, default=(user_input or {}).get(CONF_USERNAME, "")): str,
                vol.Required(CONF_PASSWORD, default=(user_input or {}).get(CONF_PASSWORD, "")): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return AsusWifiDiagOptionsFlow(config_entry)


class AsusWifiDiagOptionsFlow(config_entries.OptionsFlow):
    """Handle ASUS WiFi Diagnostics options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry
        self._devices = parse_device_dicts(
            list(
                config_entry.options.get(
                    CONF_DEVICES, config_entry.data.get(CONF_DEVICES, [])
                )
            )
        )
        self._editing_device_key: str | None = None

    def _device_choices(self) -> dict[str, str]:
        """Return host choices for edit/remove steps."""
        return {host.host: f"{host.ap_name} ({host.host})" for host in self._devices}

    def _build_options_payload(
        self, extra: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Build the stored options payload."""
        payload: dict[str, Any] = {
            CONF_DEVICES: host_targets_to_dicts(self._devices),
            CONF_SCAN_INTERVAL_MINUTES: self._config_entry.options.get(
                CONF_SCAN_INTERVAL_MINUTES, DEFAULT_SCAN_INTERVAL_MINUTES
            ),
            CONF_HIDE_DOWN_RADIOS: self._config_entry.options.get(
                CONF_HIDE_DOWN_RADIOS, DEFAULT_HIDE_DOWN_RADIOS
            ),
            CONF_UTILIZATION_THRESHOLD: self._config_entry.options.get(
                CONF_UTILIZATION_THRESHOLD, DEFAULT_UTILIZATION_THRESHOLD
            ),
            CONF_INTERFERENCE_THRESHOLD: self._config_entry.options.get(
                CONF_INTERFERENCE_THRESHOLD, DEFAULT_INTERFERENCE_THRESHOLD
            ),
            CONF_CLIENT_LOAD_THRESHOLD: self._config_entry.options.get(
                CONF_CLIENT_LOAD_THRESHOLD, DEFAULT_CLIENT_LOAD_THRESHOLD
            ),
        }
        if extra:
            payload.update(extra)
        return payload

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the action menu."""
        if user_input is not None:
            action = user_input[CONF_ACTION]
            if action == ACTION_ADD_DEVICE:
                return await self.async_step_add_device()
            if action == ACTION_EDIT_DEVICE:
                return await self.async_step_select_edit_device()
            if action == ACTION_REMOVE_DEVICE:
                return await self.async_step_select_remove_device()
            if action == ACTION_GENERAL_SETTINGS:
                return await self.async_step_general_settings()

        schema = vol.Schema(
            {
                vol.Required(CONF_ACTION): vol.In(
                    {
                        ACTION_ADD_DEVICE: "Add device",
                        ACTION_EDIT_DEVICE: "Edit device",
                        ACTION_REMOVE_DEVICE: "Remove device",
                        ACTION_GENERAL_SETTINGS: "General settings",
                    }
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_add_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a device."""
        errors: dict[str, str] = {}
        if user_input is not None:
            device = HostTarget(
                ap_name=user_input[CONF_NAME],
                host=user_input[CONF_HOST],
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )
            try:
                await validate_host(device)
            except PermissionError:
                errors["base"] = "invalid_auth"
            except (TimeoutError, OSError, asyncssh.Error):
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "unknown"
            else:
                self._devices.append(device)
                return self.async_create_entry(
                    title="", data=self._build_options_payload()
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=(user_input or {}).get(CONF_NAME, "")): str,
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
                vol.Required(CONF_USERNAME, default=(user_input or {}).get(CONF_USERNAME, "")): str,
                vol.Required(CONF_PASSWORD, default=(user_input or {}).get(CONF_PASSWORD, "")): str,
            }
        )
        return self.async_show_form(step_id="add_device", data_schema=schema, errors=errors)

    async def async_step_select_edit_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select a device to edit."""
        if user_input is not None:
            self._editing_device_key = str(user_input[CONF_DEVICE_KEY])
            return await self.async_step_edit_device()

        schema = vol.Schema(
            {vol.Required(CONF_DEVICE_KEY): vol.In(self._device_choices())}
        )
        return self.async_show_form(
            step_id="select_edit_device", data_schema=schema
        )

    async def async_step_edit_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit a selected device."""
        target = next(
            (device for device in self._devices if device.host == self._editing_device_key),
            None,
        )
        if target is None:
            return await self.async_step_init()

        errors: dict[str, str] = {}
        if user_input is not None:
            updated = HostTarget(
                ap_name=user_input[CONF_NAME],
                host=user_input[CONF_HOST],
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
            )
            try:
                await validate_host(updated)
            except PermissionError:
                errors["base"] = "invalid_auth"
            except (TimeoutError, OSError, asyncssh.Error):
                errors["base"] = "cannot_connect"
            except ValueError:
                errors["base"] = "unknown"
            else:
                self._devices = [
                    updated if device.host == self._editing_device_key else device
                    for device in self._devices
                ]
                return self.async_create_entry(
                    title="", data=self._build_options_payload()
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=(user_input or {}).get(CONF_NAME, target.ap_name)): str,
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, target.host)): str,
                vol.Required(CONF_USERNAME, default=(user_input or {}).get(CONF_USERNAME, target.username)): str,
                vol.Required(CONF_PASSWORD, default=(user_input or {}).get(CONF_PASSWORD, target.password)): str,
            }
        )
        return self.async_show_form(step_id="edit_device", data_schema=schema, errors=errors)

    async def async_step_select_remove_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select a device to remove."""
        if user_input is not None:
            self._editing_device_key = str(user_input[CONF_DEVICE_KEY])
            return await self.async_step_confirm_remove_device()

        schema = vol.Schema(
            {vol.Required(CONF_DEVICE_KEY): vol.In(self._device_choices())}
        )
        return self.async_show_form(
            step_id="select_remove_device", data_schema=schema
        )

    async def async_step_confirm_remove_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm removing the selected device."""
        if user_input is not None:
            self._devices = [
                device
                for device in self._devices
                if device.host != self._editing_device_key
            ]
            return self.async_create_entry(
                title="", data=self._build_options_payload()
            )

        return self.async_show_form(step_id="confirm_remove_device")

    async def async_step_general_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure general settings."""
        if user_input is not None:
            return self.async_create_entry(
                title="", data=self._build_options_payload(user_input)
            )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL_MINUTES,
                    default=self._config_entry.options.get(
                        CONF_SCAN_INTERVAL_MINUTES, DEFAULT_SCAN_INTERVAL_MINUTES
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=120)),
                vol.Required(
                    CONF_HIDE_DOWN_RADIOS,
                    default=self._config_entry.options.get(
                        CONF_HIDE_DOWN_RADIOS, DEFAULT_HIDE_DOWN_RADIOS
                    ),
                ): bool,
                vol.Required(
                    CONF_UTILIZATION_THRESHOLD,
                    default=self._config_entry.options.get(
                        CONF_UTILIZATION_THRESHOLD, DEFAULT_UTILIZATION_THRESHOLD
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Required(
                    CONF_INTERFERENCE_THRESHOLD,
                    default=self._config_entry.options.get(
                        CONF_INTERFERENCE_THRESHOLD, DEFAULT_INTERFERENCE_THRESHOLD
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Required(
                    CONF_CLIENT_LOAD_THRESHOLD,
                    default=self._config_entry.options.get(
                        CONF_CLIENT_LOAD_THRESHOLD, DEFAULT_CLIENT_LOAD_THRESHOLD
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=200)),
            }
        )
        return self.async_show_form(
            step_id="general_settings", data_schema=schema
        )
