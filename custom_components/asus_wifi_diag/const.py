"""Constants for the ASUS WiFi Diagnostics integration."""

from datetime import timedelta

DOMAIN = "asus_wifi_diag"
SCAN_INTERVAL = timedelta(minutes=5)
COORDINATOR = "coordinator"

CONF_DEVICES = "devices"
CONF_NAME = "name"
CONF_HOST = "host"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_SCAN_INTERVAL_MINUTES = "scan_interval_minutes"
CONF_HIDE_DOWN_RADIOS = "hide_down_radios"
CONF_UTILIZATION_THRESHOLD = "utilization_threshold"
CONF_INTERFERENCE_THRESHOLD = "interference_threshold"
CONF_CLIENT_LOAD_THRESHOLD = "client_load_threshold"
CONF_ACTION = "action"
CONF_DEVICE_KEY = "device_key"

DEFAULT_SCAN_INTERVAL_MINUTES = 5
DEFAULT_HIDE_DOWN_RADIOS = True
DEFAULT_UTILIZATION_THRESHOLD = 70
DEFAULT_INTERFERENCE_THRESHOLD = 20
DEFAULT_CLIENT_LOAD_THRESHOLD = 25
