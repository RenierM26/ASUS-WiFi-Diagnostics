"""Minimal ASUS WiFi diagnostics collector helpers for Home Assistant."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import re
from typing import Any

import asyncssh

from .const import CONF_HOST, CONF_NAME, CONF_PASSWORD, CONF_USERNAME

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class HostTarget:
    """Describe one router host target."""

    ap_name: str
    host: str
    username: str
    password: str


@dataclass(frozen=True)
class RadioTarget:
    """Describe one router radio target."""

    radio_id: str
    ap_name: str
    host: str
    band: str
    iface: str


async def validate_host(host_target: HostTarget) -> None:
    """Validate connectivity and credentials for one host target."""
    _LOGGER.debug(
        "Validating ASUS host %s (%s) with username %s",
        host_target.ap_name,
        host_target.host,
        host_target.username,
    )
    connection: asyncssh.SSHClientConnection | None = None
    try:
        connection = await asyncssh.connect(
            host_target.host,
            username=host_target.username,
            password=host_target.password,
            known_hosts=None,
            login_timeout=10,
        )
        _LOGGER.debug(
            "SSH validation login succeeded for host %s (%s)",
            host_target.ap_name,
            host_target.host,
        )
        result = await _run_connection_command(
            connection,
            "nvram get model 2>/dev/null || nvram get productid 2>/dev/null || true",
            timeout=10,
        )
        _LOGGER.debug(
            "Validation probe command succeeded for host %s (%s), result=%r",
            host_target.ap_name,
            host_target.host,
            result,
        )
    except Exception as err:
        _LOGGER.debug(
            "Validation failed for host %s (%s): %s: %s",
            host_target.ap_name,
            host_target.host,
            err.__class__.__name__,
            err,
            exc_info=True,
        )
        raise
    finally:
        if connection is not None:
            connection.close()
            await connection.wait_closed()


def parse_device_dicts(device_dicts: list[dict[str, str]]) -> list[HostTarget]:
    """Convert stored device dicts to host targets."""
    hosts: list[HostTarget] = []
    for device in device_dicts:
        ap_name = str(device.get(CONF_NAME, "")).strip()
        host = str(device.get(CONF_HOST, "")).strip()
        username = str(device.get(CONF_USERNAME, "")).strip()
        password = str(device.get(CONF_PASSWORD, "")).strip()
        if not ap_name or not host or not username or not password:
            continue
        hosts.append(
            HostTarget(
                ap_name=ap_name,
                host=host,
                username=username,
                password=password,
            )
        )
    return hosts


def host_targets_to_dicts(hosts: list[HostTarget]) -> list[dict[str, str]]:
    """Convert host targets to stored device dicts."""
    return [
        {
            CONF_NAME: host.ap_name,
            CONF_HOST: host.host,
            CONF_USERNAME: host.username,
            CONF_PASSWORD: host.password,
        }
        for host in hosts
    ]


async def _run_connection_command(
    connection: asyncssh.SSHClientConnection, remote_cmd: str, timeout: int = 15
) -> str:
    """Run a command over an existing SSH connection."""
    result = await asyncio.wait_for(
        connection.run(remote_cmd, check=False),
        timeout=timeout,
    )
    stdout = result.stdout
    if isinstance(stdout, bytes):
        stdout = stdout.decode()
    return (stdout or "").strip()


def _find(pattern: str, text: str) -> str:
    match = re.search(pattern, text, re.MULTILINE)
    return match.group(1) if match else ""


def _clean_nvram(value: str) -> str | None:
    value = value.strip()
    return value or None


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def _band_from_nband(nband: str) -> str:
    if nband == "2":
        return "2.4g"
    if nband == "1":
        return "5g"
    return "unknown"


def _parse_wl_nvram(text: str) -> dict[str, dict[str, str]]:
    radios: dict[str, dict[str, str]] = {}
    for line in text.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        match = re.match(r"^(wl\d+)_(.+)$", key)
        if not match:
            continue
        unit = match.group(1)
        field = match.group(2)
        radios.setdefault(unit, {})[field] = value.strip()
    return radios


def parse_status(text: str) -> dict[str, Any]:
    """Parse `wl status` output."""
    return {
        "ssid": _find(r'^SSID: "(.*)"', text),
        "channel": _find(r"Channel: ([^\s]+)", text),
        "noise_dbm": _find(r"noise: (-?\d+) dBm", text),
        "qbss_percent": _find(
            r"QBSS Channel Utilization:\s+0x[0-9a-fA-F]+\s*\((\d+)\s*%\)",
            text,
        ),
    }


def parse_cca(text: str) -> dict[str, Any]:
    """Parse `cca_get_stats` output."""
    match = re.search(
        r"Using channel\s+(\S+).*?\nSummaries:\n.*?\n(\S+)\s+(\d+)\s+(\d+)%\s+\w+\s+(\d+)%\s+\w+\s+(\d+)%\s+\w+\s+(\d+)",
        text,
        re.DOTALL,
    )
    if not match:
        return {}
    ibss = int(match.group(4))
    obss = int(match.group(5))
    interf = int(match.group(6))
    return {
        "cca_channel": match.group(1),
        "cca_duration": match.group(3),
        "cca_ibss_percent": ibss,
        "cca_obss_percent": obss,
        "cca_interf_percent": interf,
        "cca_seconds": match.group(7),
        "cca_score": ibss + obss + interf,
    }


def parse_bs(text: str) -> dict[str, Any]:
    """Parse `bs_data` output."""
    client_count = 0
    for line in text.splitlines():
        if re.match(r"^[0-9A-Fa-f:]{17}\s", line.strip()):
            client_count += 1
    summary = re.search(r"\(overall\)\s+-\s+([0-9.]+)\s+([0-9.]+)%", text)
    return {
        "client_count": client_count,
        "data_mbps": summary.group(1) if summary else "",
        "air_use_percent": summary.group(2) if summary else "",
    }


def parse_txpwr_target_max(text: str) -> str | None:
    """Parse `wl txpwr_target_max` output and return one representative value."""
    tail = text.rsplit(":", 1)[-1]
    values = re.findall(r"-?\d+(?:\.\d+)?", tail)
    return values[0] if values else None


async def _discover_radios(
    connection: asyncssh.SSHClientConnection,
    ap_name: str,
    host: str,
) -> list[RadioTarget]:
    """Discover radio interfaces and bands for a router host."""
    wl_ifnames = await _run_connection_command(
        connection,
        "nvram get wl_ifnames 2>/dev/null || true",
    )
    wl_nvram = await _run_connection_command(
        connection,
        "nvram show 2>/dev/null | grep -E '^(wl[0-9]_(ifname|nband|unit))=' | sort || true",
    )

    allowed_ifaces = {iface for iface in wl_ifnames.split() if iface}
    radio_map = _parse_wl_nvram(wl_nvram)

    radios: list[RadioTarget] = []
    five_g_index = 0
    for _unit_name, fields in sorted(radio_map.items()):
        iface = fields.get("ifname", "")
        if not iface or (allowed_ifaces and iface not in allowed_ifaces):
            continue

        band = _band_from_nband(fields.get("nband", ""))
        if band == "5g":
            five_g_index += 1
            if five_g_index > 1:
                band = f"5g-{five_g_index}"

        radio_id = f"{_slug(ap_name)}_{iface}"
        radios.append(
            RadioTarget(
                radio_id=radio_id,
                ap_name=ap_name,
                host=host,
                band=band,
                iface=iface,
            )
        )

    return radios


async def _collect_host(
    host_target: HostTarget,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Collect metadata and radio diagnostics for one host over one SSH connection."""
    connection = await asyncssh.connect(
        host_target.host,
        username=host_target.username,
        password=host_target.password,
        known_hosts=None,
        login_timeout=10,
    )
    try:
        model = _clean_nvram(
            await _run_connection_command(connection, "nvram get model 2>/dev/null || true")
        )
        model_id = _clean_nvram(
            await _run_connection_command(connection, "nvram get productid 2>/dev/null || true")
        )
        serial_number = _clean_nvram(
            await _run_connection_command(
                connection,
                "nvram get serial_no 2>/dev/null || nvram get serialno 2>/dev/null || true",
            )
        )
        location_code = _clean_nvram(
            await _run_connection_command(
                connection,
                "nvram get location_code 2>/dev/null || true",
            )
        )
        firmver = _clean_nvram(
            await _run_connection_command(connection, "nvram get firmver 2>/dev/null || true")
        )
        buildno = _clean_nvram(
            await _run_connection_command(connection, "nvram get buildno 2>/dev/null || true")
        )

        firmware = firmver
        if firmver and buildno:
            firmware = f"{firmver} (build {buildno})"

        device = {
            "host": host_target.host,
            "name": host_target.ap_name,
            "model": model or host_target.ap_name,
            "model_id": model_id,
            "serial_number": serial_number,
            "location_code": location_code,
            "firmware": firmware,
            "manufacturer": "ASUS",
        }

        radios = await _discover_radios(connection, host_target.ap_name, host_target.host)

        radio_results: list[dict[str, Any]] = []
        for radio in radios:
            status = await _run_connection_command(
                connection,
                f"wl -i {radio.iface} status 2>/dev/null || true",
            )
            base = {
                "radio_id": radio.radio_id,
                "ap_name": radio.ap_name,
                "host": radio.host,
                "band": radio.band,
                "iface": radio.iface,
            }
            if not status or "Not associated" in status:
                radio_results.append({**base, "radio_up": False})
                continue

            bs_data = await _run_connection_command(
                connection,
                f"wl -i {radio.iface} bs_data 2>/dev/null || true",
            )
            cca = await _run_connection_command(
                connection,
                f"wl -i {radio.iface} cca_get_stats 2>/dev/null || true",
            )
            txpwr_target_max = await _run_connection_command(
                connection,
                f"wl -i {radio.iface} txpwr_target_max 2>/dev/null || true",
            )

            result: dict[str, Any] = {**base, "radio_up": True}
            result.update(parse_status(status))
            result.update(parse_cca(cca))
            result.update(parse_bs(bs_data))
            result["txpwr_target_max"] = parse_txpwr_target_max(txpwr_target_max)
            radio_results.append(result)
    finally:
        connection.close()
        await connection.wait_closed()

    return device, radio_results


async def collect_all(hosts: list[HostTarget]) -> dict[str, Any]:
    """Collect diagnostics for all configured hosts and discovered radios."""
    devices: dict[str, dict[str, Any]] = {}
    radio_results: list[dict[str, Any]] = []
    for host_target in hosts:
        device, host_results = await _collect_host(host_target)
        devices[host_target.host] = device
        radio_results.extend(host_results)

    return {"devices": devices, "radios": radio_results}
