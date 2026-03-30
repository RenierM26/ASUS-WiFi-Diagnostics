# ASUS WiFi Diagnostics

Home Assistant custom integration for collecting Wi-Fi diagnostics directly from ASUS routers over SSH.

This integration is aimed at **surfacing Wi-Fi problems**, not just exposing raw stats. It discovers radios dynamically, polls router diagnostics, and creates issue-oriented sensors for airtime pressure, interference, client load, and radio health.

## Features

- One integration entry with **multiple ASUS APs**
- Dynamic radio discovery using router NVRAM and `wl`
- SSH-based polling using `asyncssh`
- AP-level and radio-level diagnostic sensors
- Problem-focused binary sensors for common Wi-Fi issues
- Thresholds configurable through the Home Assistant options flow
- `hide_down_radios` support that preserves tracked-radio semantics

## What it collects

### AP-level
- Location Code
- WiFi Issue Present

### Radio-level
- Channel
- Noise
- QBSS Utilization
- Client Count
- Airtime Use
- CCA Own BSS
- CCA Other BSS
- CCA Interference
- TX Power Target Max
- Radio Down
- High Utilization
- High Interference
- High Client Load
- WiFi Issue

Some low-value diagnostic entities are disabled by default.

## Requirements

- Home Assistant with support for custom integrations
- ASUS router(s) with SSH access enabled
- Router shell with `nvram` and `wl` available

## Installation

### Manual
1. Copy `config/custom_components/asus_wifi_diag` into your Home Assistant `custom_components` directory:
   - `<config>/custom_components/asus_wifi_diag`
2. Restart Home Assistant.
3. Add **ASUS WiFi Diagnostics** from **Settings -> Devices & Services -> Add Integration**.

## Configuration

### Initial setup
The config flow asks for the first AP:
- Name
- Host
- Username
- Password

Credentials are validated before the entry is created. Invalid auth or connectivity problems do **not** save a broken entry.

### Adding more APs
Additional APs are added through the integration's **Options** flow, not by creating another integration entry.

### General options
The options flow also exposes:
- Scan interval
- Hide down radios
- Utilization threshold
- Interference threshold
- Client load threshold

## Discovery model

Radio interfaces are discovered dynamically per AP using router commands such as:
- `nvram get wl_ifnames`
- `nvram show 2>/dev/null | grep -E '^(wl[0-9]_(ifname|nband|unit))=' | sort`
- `wl -i <iface> status`

This avoids hardcoded per-model radio maps while keeping entity identity stable per discovered interface.

## Notes

- This integration currently identifies AP devices using the configured host value.
- If you publish screenshots, debug logs, or Home Assistant `.storage` files, make sure you sanitize local IPs, usernames, and runtime metadata first.
- `TX Power Target Max` is normalized to a single representative value from the router command output.

## Troubleshooting

### Authentication failed
- Confirm SSH is enabled on the router
- Confirm username and password are correct
- Test SSH manually

### Cannot connect
- Confirm the router is reachable from Home Assistant
- Confirm firewall rules allow SSH
- Confirm the host/IP is correct

### Radios missing
- Verify the router exposes `wl` and `nvram`
- Verify the discovered interfaces manually:

```sh
nvram get wl_ifnames
nvram show 2>/dev/null | grep -E '^(wl[0-9]_(ifname|nband|unit))=' | sort
```

### Check TX Power Target Max manually
Run per interface on the router:

```sh
wl -i <iface> txpwr_target_max
```

## Status

Early custom integration / work-in-progress, but already usable for local diagnostics and issue surfacing.
