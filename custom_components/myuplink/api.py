
"""API for myUplink bound to Home Assistant OAuth."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http import HTTPStatus
from time import monotonic
import json
import logging
from typing import Any

from aiohttp import (
    ClientConnectionError,
    ClientResponse,
    ClientResponseError,
    ClientSession,
    ClientTimeout,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    Platform,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import (
    API_HOST,
    API_VERSION,
    CONF_ADDITIONAL_PARAMETER,
    CONF_ENABLE_SMART_HOME_MODE,
    CONF_ENABLE_SMART_HOME_ZONE,
    CONF_SMART_HOME_ZONE_DEVICE_IDS,
    CONF_FETCH_FIRMWARE,
    CONF_FIRMWARE_CACHE_HOURS,
    DEFAULT_FIRMWARE_CACHE_HOURS,
    CONF_FETCH_NOTIFICATIONS,
    CONF_PARAMETER_WHITELIST,
    CONF_PLATFORM_OVERRIDE,
    CONF_WRITABLE_OVERRIDE,
    CONF_WRITABLE_WITHOUT_SUBSCRIPTION,
    DEFAULT_PLATFORM_OVERRIDE,
    DEFAULT_WRITABLE_OVERRIDE,
)

_LOGGER = logging.getLogger(__name__)
_REQUEST_TIMEOUT = ClientTimeout(total=15)
_GET_ATTEMPTS = 3
_METADATA_RETRY_SECONDS = 1800
_SUBSCRIPTION_CACHE_SECONDS = 21600
_COMMAND_AUTH_MAX_AGE = 900
_OPTIONAL_QUOTA_RESERVE = 3



class AsyncConfigEntryAuth:
    """Provide myUplink authentication tied to an OAuth2 based config entry."""

    def __init__(
        self,
        websession: ClientSession,
        oauth_session: config_entry_oauth2_flow.OAuth2Session,
    ) -> None:
        """Initialize myUplink auth."""
        self._websession = websession
        self._oauth_session = oauth_session
        self.rate_limit_limit: int | None = None
        self.rate_limit_remaining: int | None = None
        self.rate_limit_reset_at: datetime | None = None

    async def async_get_access_token(self) -> str:
        """Return a valid access token."""
        await self._oauth_session.async_ensure_token_valid()

        return self._oauth_session.token["access_token"]

    def _update_rate_limit_headers(self, response: ClientResponse) -> None:
        """Extract and update rate limit headers from response.

        RateLimit-Limit: maximum requests allowed in the current window (e.g., 25)
        RateLimit-Remaining: requests still available in the current window
        RateLimit-Reset: seconds until the current window expires
        """
        limit = self._header_int(response, "RateLimit-Limit")
        if limit is not None:
            self.rate_limit_limit = limit

        remaining = self._header_int(response, "RateLimit-Remaining")
        if remaining is not None:
            self.rate_limit_remaining = remaining

        reset_seconds = self._header_int(response, "RateLimit-Reset")
        if reset_seconds is not None:
            self.rate_limit_reset_at = datetime.now() + timedelta(seconds=reset_seconds)
            _LOGGER.debug(
                "Rate limit window: %s/%s remaining, resets in %d seconds",
                self.rate_limit_remaining,
                self.rate_limit_limit,
                reset_seconds,
            )

    def _header_int(self, response: ClientResponse, name: str) -> int | None:
        value = response.headers.get(name)
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            _LOGGER.debug("Could not parse %s header value: %r", name, value)
            return None

    async def request(self, method, path, *, request_slot, preflight=None, **kwargs) -> ClientResponse:
        """Make an authorized request with rate limit window awareness."""
        headers = kwargs.pop("headers", None)

        if headers is None:
            headers = {}
        else:
            headers = dict(headers)

        url = f"{API_HOST}/{API_VERSION}/{path}"
        attempts = _GET_ATTEMPTS if method.upper() == "GET" else 1
        for attempt in range(attempts):
            headers["authorization"] = f"Bearer {await self.async_get_access_token()}"
            async with request_slot():
                if preflight is not None:
                    preflight()
                _LOGGER.debug("myUplink HTTP attempt %s %s", method.upper(), path)
                response = await self._websession.request(
                    method, url, headers=headers, timeout=_REQUEST_TIMEOUT, **kwargs
                )
                self._update_rate_limit_headers(response)
                if response.status != HTTPStatus.TOO_MANY_REQUESTS:
                    return response

                delay = self._retry_delay(response, attempt)
                self.rate_limit_remaining = 0
                self.rate_limit_reset_at = datetime.now() + timedelta(seconds=delay)
                if attempt + 1 == attempts:
                    return response

            response.release()
            _LOGGER.warning("myUplink rate limited GET %s; retrying in %.1fs", path, delay)
            await asyncio.sleep(delay + 0.1)

        raise AssertionError("Unreachable request retry state")

    def _retry_delay(self, response: ClientResponse, attempt: int) -> float:
        """Use the later server deadline when both quota headers are present."""
        reset_delay = 0.0
        if self.rate_limit_reset_at is not None:
            reset_delay = (self.rate_limit_reset_at - datetime.now()).total_seconds()

        retry_delay = 0.0
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                retry_delay = int(retry_after)
            except ValueError:
                with suppress(ValueError, TypeError, OverflowError):
                    deadline = parsedate_to_datetime(retry_after)
                    if deadline.tzinfo is None:
                        deadline = deadline.replace(tzinfo=timezone.utc)
                    retry_delay = (deadline - datetime.now(timezone.utc)).total_seconds()

        return max(reset_delay, retry_delay, 0.0) or 2 ** attempt


class Subscription:
    """Class that represents the subscription in the myUplink API."""

    def __init__(self, raw_data: dict) -> None:
        """Initialize a subscription object."""
        self.raw_data = raw_data

    @property
    def type(self) -> str:
        """Return the subscription type."""
        return self.raw_data["type"]

    @property
    def valid_until(self) -> datetime:
        """Return datetime value of 'validUntil'."""
        return datetime.fromisoformat(self.raw_data["validUntil"])


class Notification:
    """Class that represents the notificationobject in the myUplink API."""

    def __init__(self, raw_data: dict) -> None:
        """Initialize a notification object."""
        self.raw_data = raw_data

    @property
    def id(self) -> str:
        """Return the ID of the notification."""
        return self.raw_data["id"]

    @property
    def alarm_number(self) -> int:
        """Return the alarm number of the notification."""
        return int(self.raw_data["alarmNumber"])

    @property
    def device_id(self) -> str:
        """Return the device ID of the notification."""
        return self.raw_data["deviceId"]

    @property
    def severity(self) -> int:
        """Return the severity of the notification."""
        return int(self.raw_data["severity"])

    @property
    def status(self) -> str:
        """Return the status of the notification."""
        return self.raw_data["status"]

    @property
    def created_datetime(self) -> str:
        """Return the created date time of the notification."""
        return self.raw_data["createdDatetime"]

    @property
    def header(self) -> str:
        """Return the header of the notification."""
        return self.raw_data["header"]

    @property
    def description(self) -> str:
        """Return the description of the notification."""
        return self.raw_data["description"]

    @property
    def equipment(self) -> str:
        """Return the equipment of the notification."""
        return self.raw_data["equipName"]


class FirmwareInfo:
    """Class that represents the firmware info object in the myUplink API."""

    def __init__(self, raw_data: dict) -> None:
        """Initialize a firmware object."""
        self.raw_data = raw_data

    @property
    def device_id(self) -> str:
        """Return the ID of the device."""
        return self.raw_data["deviceId"]

    @property
    def firmware_id(self) -> int:
        """Return the ID of the firmware."""
        return int(self.raw_data["firmwareId"])

    @property
    def current_version(self) -> str | None:
        """Return the current firmware version of the device."""
        if self.raw_data.get("currentFwVersion", "").strip() == "":
            return None
        return self.raw_data["currentFwVersion"].strip()

    @property
    def pending_version(self) -> str | None:
        """Return the pending firmware version of the device."""
        if self.raw_data.get("pendingFwVersion", "").strip() == "":
            return None
        return self.raw_data["pendingFwVersion"].strip()

    @property
    def desired_version(self) -> str | None:
        """Return the desired firmware version of the device."""
        if self.raw_data.get("desiredFwVersion", "").strip() == "":
            return None
        return self.raw_data["desiredFwVersion"].strip()


class Parameter:
    """Class that represents a parameter object in the myUplink API."""

    def __init__(self, raw_data: dict, device: Device) -> None:
        """Initialize a parameter object."""
        self.raw_data = raw_data
        self.device = device

    @property
    def category(self) -> str:
        """Return the category of the parameter."""
        if "Text not found" in self.raw_data["category"]:
            return ""
        return self.raw_data["category"]

    @property
    def id(self) -> int:
        """Return the ID of the parameter."""
        return int(self.raw_data["parameterId"])

    @property
    def name(self) -> str:
        """Return the name of the parameter."""
        return self.raw_data["parameterName"].replace("\xad", "")

    @property
    def unit(self) -> str:
        """Return the unit of the parameter."""
        return self.get_unit(self.raw_data["parameterUnit"])

    @property
    def is_writable(self) -> bool:
        """Return if the parameter is writable."""
        if (
            self.device.system.premium_manage
            or self.device.system.api.writable_without_subscription
        ):
            if self.id in self.device.system.api.writable_override:
                return self.device.system.api.writable_override[self.id]

            return self.raw_data["writable"]
        return False

    @property
    def timestamp(self) -> str:
        """Return the timestamp of the parameter."""
        return self.raw_data["timestamp"]

    @property
    def value(self) -> float | None:
        """Return the value of the paramter."""
        if self.raw_data["value"] == -32768:
            return None

        return self.raw_data["value"]

    @property
    def string_value(self) -> str:
        """Return the string value of the parameter."""
        return self.raw_data["strVal"]

    @property
    def smart_home_categories(self) -> list[str]:
        """Return the smart home categories of the parameter."""
        return self.raw_data["smartHomeCategories"]

    @property
    def min_value(self) -> int:
        """Return the min value of the parameter."""
        return self.raw_data["minValue"]

    @property
    def max_value(self) -> int:
        """Return the max value of the parameter."""
        return self.raw_data["maxValue"]

    @property
    def step_value(self) -> int:
        """Return the step value of the parameter."""
        return self.raw_data.get("stepValue", 1)

    @property
    def enum_values(self) -> list[dict]:
        """Return the enum values of the parameter."""
        return self.raw_data["enumValues"]

    @property
    def enum_text(self) -> str | None:
        """Return the enum text matching the current value.

        The ``strVal`` returned by the API does not always match one of the
        enum option texts (e.g. it may carry a unit or a different format), so
        map the raw value onto its ``enumValues`` entry to obtain the matching
        option text. Returns ``None`` when the value has no matching entry.
        """
        raw_value = self.raw_data["value"]
        value_strings = {str(raw_value)}
        if isinstance(raw_value, float) and raw_value.is_integer():
            value_strings.add(str(int(raw_value)))
        for enum_value in self.enum_values:
            if enum_value.get("value") in value_strings:
                return enum_value["text"]
        return None

    @property
    def scale_value(self) -> float:
        """Return the scale value of the parameter."""
        if self.raw_data["scaleValue"]:
            return float(self.raw_data["scaleValue"])

        return 1.0

    @property
    def zone_id(self) -> str:
        """Return the zone id of the parameter."""
        return self.raw_data["zoneId"]

    async def update_parameter(self, value) -> None:
        """Set parameter value if writable."""
        if not self.is_writable:
            return
        await self.device.system.api.patch_parameter(
            self.device.id, str(self.id), value
        )

    def get_platform(self) -> Platform:
        """Try to identify entity platform."""
        if self.id in self.device.system.api.platform_override:
            return self.device.system.api.platform_override[self.id]

        if (
            len(self.enum_values) == 2
            and self.enum_values[0]["value"] == "0"
            and self.enum_values[1]["value"] == "1"
        ) or (
            len(self.enum_values) == 0
            and self.min_value == 0
            and self.max_value == 1
            and self.step_value == 1
        ):
            if self.is_writable:
                return Platform.SWITCH
            return Platform.BINARY_SENSOR

        if len(self.enum_values) > 0 and self.is_writable:
            return Platform.SELECT

        if (
            self.max_value is not None or self.min_value is not None
        ) and self.is_writable:
            return Platform.NUMBER

        return Platform.SENSOR

    def get_unit(self, parameter_unit) -> str:
        """Try to get the correct home assistant unit."""
        if parameter_unit != "":
            for units in (
                UnitOfEnergy,
                UnitOfFrequency,
                UnitOfPower,
                UnitOfTemperature,
                UnitOfTime,
            ):
                with suppress(ValueError):
                    for unit in units:
                        if parameter_unit.lower() == unit.lower():
                            return str(unit)

        return parameter_unit


class Zone:
    """Class that represents a zone object in the myUplink API."""

    def __init__(self, raw_data: dict, device: Device) -> None:
        """Initialize a zone object."""
        self.raw_data = raw_data
        self.device = device

    @property
    def id(self) -> int:
        """Return the ID of the zone."""
        return int(self.raw_data["zoneId"])

    @property
    def name(self) -> str:
        """Return the name of the zone."""
        return self.raw_data["name"]

    @property
    def is_command_only(self) -> bool:
        """Return if the zone is command only."""
        return bool(self.raw_data["commandOnly"])

    @property
    def supported_modes(self) -> str | None:
        """Return the supported modes of the zone."""
        return self.raw_data.get("supportedModes")

    @property
    def mode(self) -> str:
        """Return the current mode of the zone."""
        return self.raw_data["mode"]

    @property
    def temperature(self) -> float | None:
        """Return the current temperature of the zone."""
        return (
            float(self.raw_data.get("temperature"))
            if self.raw_data.get("temperature") is not None
            else None
        )

    @property
    def setpoint(self) -> float | None:
        """Return the target temperature of the zone."""
        return (
            float(self.raw_data.get("setpoint"))
            if self.raw_data.get("setpoint") is not None
            else None
        )

    @property
    def setpoint_heating(self) -> float | None:
        """Return the heating setpoint value of the zone."""
        return (
            float(self.raw_data.get("setpointHeat"))
            if self.raw_data.get("setpointHeat") is not None
            else None
        )

    @property
    def setpoint_cooling(self) -> float | None:
        """Return the cooling setpoint value of the zone."""
        return (
            float(self.raw_data.get("setpointCool"))
            if self.raw_data.get("setpointCool") is not None
            else None
        )

    @property
    def setpoint_range_min(self) -> int | None:
        """Return the minimum temperature range of the zone."""
        return (
            int(self.raw_data.get("setpointRangeMin"))
            if self.raw_data.get("setpointRangeMin") is not None
            else None
        )

    @property
    def setpoint_range_max(self) -> int | None:
        """Return the maximum temperature range of the zone."""
        return (
            int(self.raw_data.get("setpointRangeMax"))
            if self.raw_data.get("setpointRangeMax") is not None
            else None
        )

    @property
    def is_celsius(self) -> bool:
        """Return if the temperature in the zone is specified as celsius (true) or fahrenheit (false)."""
        return (
            bool(self.raw_data.get("isCelsius"))
            if self.raw_data.get("isCelsius") is not None
            else True
        )

    @property
    def indoor_co2(self) -> int | None:
        """Return the indoor co2 level of the zone."""
        return (
            int(self.raw_data.get("indoorCo2"))
            if self.raw_data.get("indoorCo2") is not None
            else None
        )

    @property
    def indoor_humidity(self) -> float | None:
        """Return the indoor humidity of the zone."""
        return (
            float(self.raw_data.get("indoorHumidity"))
            if self.raw_data.get("indoorHumidity") is not None
            else None
        )

    async def update_zone_property(self, property_name: str, value) -> None:
        """Patch zone if writable."""
        if self.is_command_only:
            return
        await self.device.system.api.patch_zone_property(
            self.device.id, str(self.id), property_name, value
        )
        self.raw_data[property_name] = value


class Device:
    """Class that represents a device object in the myUplink API."""

    # Firmware info
    firmware_info: FirmwareInfo | None = None
    firmware_fresh = False
    firmware_fetched_at: datetime | None = None

    # List of collected notifications
    notifications: list[Notification] = []

    # List of collected parameters
    parameters: list[Parameter] = []

    # List of collected zones
    zones: list[Zone] = []
    zones_fresh = False

    def __init__(self, raw_data: dict, system: System) -> None:
        """Initialize a device object."""
        self.raw_data = raw_data
        self.system = system
        self.firmware_info = None
        self.firmware_fresh = False
        self.firmware_fetched_at = None
        self.notifications = []
        self.notifications_fresh = False
        self.parameters = []
        self.parameters_fresh = False
        self.zones = []
        self.zones_fresh = False

    @property
    def id(self) -> str:
        """Return the ID of the device."""
        return self.raw_data["id"]

    @property
    def name(self) -> str:
        """Return the name of the device."""
        return " ".join(
            list(dict.fromkeys([self.raw_data["product"]["name"], self.system.name]))
        )

    @property
    def connection_state(self) -> str:
        """Return the connection_state of the device."""
        return self.raw_data["connectionState"]

    @property
    def serial_number(self) -> str:
        """Return the connection_state of the device."""
        return self.raw_data["product"]["serialNumber"]

    @property
    def current_firmware_version(self) -> str:
        """Return the current firmware version of the device."""
        if "firmware" in self.raw_data:
            return self.raw_data["firmware"]["currentFwVersion"]
        return self.raw_data.get("currentFwVersion", "N/A")

    @property
    def desired_firmware_version(self) -> str:
        """Return the desired firmware version of the device."""
        if "firmware" in self.raw_data:
            return self.raw_data["firmware"]["desiredFwVersion"]
        return "?"

    async def async_fetch_data(self) -> bool:
        """Fetch parameter telemetry; report freshness per device."""
        try:
            self.parameters = await self.system.api.get_parameters(self)
        except ClientResponseError as err:
            if err.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
                raise
            self.parameters_fresh = False
            _LOGGER.warning(
                "Telemetry unavailable for device %s: HTTP %s", self.id, err.status
            )
            return False
        except (TimeoutError, ClientConnectionError, ValueError) as err:
            self.parameters_fresh = False
            _LOGGER.warning(
                "Telemetry unavailable for device %s: %s", self.id, type(err).__name__
            )
            return False
        self.parameters_fresh = True
        return True


class System:
    """Class that represents a system object in the myUplink API."""

    # List of collected devices
    devices: list[Device] = []

    # Smart home mode of the system
    smart_home_mode: str = "Default"

    premium_manage: bool = False
    subscription_fresh = False

    def __init__(self, raw_data: dict, api: MyUplink) -> None:
        """Initialize a system object."""
        self.raw_data = raw_data
        self.api = api
        self.devices = []
        self.smart_home_mode = "Default"
        self.premium_manage = False
        self.subscription_fresh = False
        self.notifications_fresh = False

    @property
    def id(self) -> str:
        """Return the ID of the system."""
        return self.raw_data["systemId"]

    @property
    def name(self) -> str:
        """Return the name of the system."""
        return self.raw_data["name"]

    @property
    def security_level(self) -> str:
        """Return the security level of the system."""
        return self.raw_data["securityLevel"]

    @property
    def has_alaram(self) -> bool:
        """Return if the system has an alaram."""
        return self.raw_data.get("hasAlarm", False)

    async def async_fetch_data(self) -> None:
        """Fetch data from myUplink API."""
        if not self.devices:
            self.devices = [
                Device(device_data, self) for device_data in self.raw_data["devices"]
            ]

        if self.api.entry.options.get(CONF_ENABLE_SMART_HOME_MODE, True):
            self.smart_home_mode = await self.api.get_smart_home_mode(self)

        fetch_notifications = self.api.entry.options.get(CONF_FETCH_NOTIFICATIONS, True)
        notifications = []
        self.notifications_fresh = False
        if fetch_notifications:
            try:
                notifications = await self.api.get_notifications(self)
            except ClientResponseError as err:
                if err.status == HTTPStatus.UNAUTHORIZED:
                    raise
                _LOGGER.warning(
                    "Notifications unavailable for %s: HTTP %s", self.id, err.status
                )
            except (TimeoutError, ClientConnectionError, ValueError) as err:
                _LOGGER.warning(
                    "Notifications unavailable for %s: %s",
                    self.id,
                    type(err).__name__,
                )
            else:
                self.notifications_fresh = True

        for device in self.devices:
            device.notifications = []
            device.notifications_fresh = self.notifications_fresh
            if self.notifications_fresh:
                for notification in notifications:
                    if notification.device_id == device.id:
                        device.notifications.append(notification)

            await device.async_fetch_data()

    async def update_smart_home_mode(self, value) -> None:
        """Put smart home mode for system."""
        await self.api.put_smart_home_mode(self.id, str(value))


class Throttle:
    """Throttling requests to API with rate limit window awareness.

    The throttle respects the 25 requests per minute limit by:
    1. Tracking RateLimit-Remaining in the current window
    2. When RateLimit-Remaining = 0, waiting until RateLimit-Reset window expires
    3. Otherwise, maintaining a minimum delay of 60/25 = 2.4 seconds between requests
    """

    MIN_DELAY_SECONDS = 60 / 25
    # Start pacing requests only once the window has this many or fewer
    # requests left; above this, fire requests back-to-back.
    LOW_REMAINING_THRESHOLD = 5

    def __init__(self, auth: AsyncConfigEntryAuth) -> None:
        """Initialize throttle."""
        self._auth = auth
        self._last_request_time = datetime.now()

    def wait_seconds(self, *, optional: bool, interactive: bool) -> float:
        """Return a quota delay without holding an I/O slot while sleeping."""
        remaining = self._auth.rate_limit_remaining
        reset = self._auth.rate_limit_reset_at
        if remaining is None or reset is None:
            return 0.0
        now = datetime.now()
        until_reset = (reset - now).total_seconds()
        if until_reset <= 0:
            return 0.0
        limit = self._auth.rate_limit_limit
        reserve = min(_OPTIONAL_QUOTA_RESERVE, max(0, limit - 1)) if limit is not None else 0
        if remaining <= 0 or (optional and remaining <= reserve):
            _LOGGER.debug("myUplink quota wait %.1fs (remaining %s, reserve %s)", until_reset, remaining, reserve)
            return until_reset + 0.1
        if not interactive and remaining <= self.LOW_REMAINING_THRESHOLD:
            return max(0.0, self.MIN_DELAY_SECONDS - (now - self._last_request_time).total_seconds())
        return 0.0

    def record_request(self) -> None:
        self._last_request_time = datetime.now()


class MyUplink:
    """Class to communicate with the myUplink API."""

    # List of collected systems
    systems: list[System] = []

    def __init__(
        self, auth: AsyncConfigEntryAuth, language_code: str, entry: ConfigEntry
    ) -> None:
        """Initialize the API and store the auth so we can make requests."""
        self.auth = auth
        self.entry = entry
        self.lock = asyncio.Lock()
        self.throttle = Throttle(auth)
        self._interactive_waiters = 0
        self._interactive_idle = asyncio.Event()
        self._interactive_idle.set()
        self._firmware_cache: dict[str, tuple[str, float, datetime, FirmwareInfo]] = {}
        self._firmware_retry_at: dict[str, float] = {}
        self._subscriptions: dict[str, tuple[float, datetime | None]] = {}
        self.systems = []
        self._subscription_retry_at: dict[str, float] = {}
        self._firmware_cache_seconds = 3600 * int(
            entry.options.get(CONF_FIRMWARE_CACHE_HOURS, DEFAULT_FIRMWARE_CACHE_HOURS)
        )

        self.header = {"Accept-Language": language_code}

        self.writable_without_subscription = entry.options.get(
            CONF_WRITABLE_WITHOUT_SUBSCRIPTION, True
        )

        try:
            self.parameter_whitelist = json.loads(
                entry.options.get(CONF_PARAMETER_WHITELIST, "[]")
            )
        except json.decoder.JSONDecodeError:
            self.parameter_whitelist = []

        try:
            self.additional_parameter = json.loads(
                entry.options.get(CONF_ADDITIONAL_PARAMETER, "[]")
            )
        except json.decoder.JSONDecodeError:
            self.additional_parameter = []

        try:
            self.platform_override = json.loads(
                entry.options.get(
                    CONF_PLATFORM_OVERRIDE, json.dumps(DEFAULT_PLATFORM_OVERRIDE)
                ),
                object_hook=self.parse_int_keys,
            )
        except json.decoder.JSONDecodeError:
            self.platform_override = DEFAULT_PLATFORM_OVERRIDE

        try:
            self.writable_override = json.loads(
                entry.options.get(
                    CONF_WRITABLE_OVERRIDE, json.dumps(DEFAULT_WRITABLE_OVERRIDE)
                ),
                object_hook=self.parse_int_keys,
            )
        except json.decoder.JSONDecodeError:
            self.writable_override = DEFAULT_WRITABLE_OVERRIDE

    async def _request(self, method, path, *, optional=False, interactive=False, preflight=None, **kwargs):
        interactive = interactive or method.upper() in {"PATCH", "PUT", "POST", "DELETE"}
        return await self.auth.request(
            method, path,
            request_slot=lambda: self._request_slot(optional=optional, interactive=interactive),
            preflight=preflight,
            **kwargs,
        )

    def _release_interactive_waiter(self) -> None:
        self._interactive_waiters -= 1
        if not self._interactive_waiters:
            self._interactive_idle.set()

    @asynccontextmanager
    async def _request_slot(self, *, optional: bool, interactive: bool):
        waiting = interactive
        if waiting:
            self._interactive_waiters += 1
            self._interactive_idle.clear()
        try:
            while True:
                if not interactive:
                    await self._interactive_idle.wait()
                async with self.lock:
                    if not interactive and self._interactive_waiters:
                        continue
                    delay = self.throttle.wait_seconds(optional=optional, interactive=interactive)
                    if delay <= 0:
                        if waiting:
                            self._release_interactive_waiter()
                            waiting = False
                        try:
                            yield
                        finally:
                            self.throttle.record_request()
                        return
                await asyncio.sleep(delay)
        finally:
            if waiting:
                self._release_interactive_waiter()

    async def get_systems(self, metadata_deadline: float | None = None) -> list[System]:
        """Return all systems."""
        _LOGGER.debug("Fetch systems")
        resp = await self._request("get", "systems/me?page=1&itemsPerPage=99")
        resp.raise_for_status()
        data = await resp.json()

        systems = [System(system_data, self) for system_data in data["systems"]]
        old_zones = {
            device.id: device.zones
            for system in self.systems
            for device in system.devices
            if device.zones
        }
        _LOGGER.debug("Update systems")
        for system in systems:
            await system.async_fetch_data()
            self._apply_subscription_metadata(system)
            for device in system.devices:
                if self.entry.options.get(CONF_FETCH_FIRMWARE, True):
                    self._apply_firmware_metadata(device)
                if self._zones_enabled(device):
                    device.zones = [
                        Zone(dict(zone.raw_data), device)
                        for zone in old_zones.get(device.id, ())
                    ]

        devices = [device for system in systems for device in system.devices]
        if devices and not any(device.parameters_fresh for device in devices):
            raise UpdateFailed("No myUplink device telemetry refreshed successfully")

        # Core points are already complete. Bound the optional tail independently.
        try:
            async with asyncio.timeout_at(metadata_deadline):
                for system in systems:
                    for device in system.devices:
                        if self._zones_enabled(device):
                            await self._update_zone_metadata(device)
                for system in systems:
                    await self._update_subscription_metadata(system)
                    for device in system.devices:
                        if self.entry.options.get(CONF_FETCH_FIRMWARE, True):
                            await self.update_firmware_metadata(device)
        except TimeoutError:
            _LOGGER.warning("Metadata refresh budget expired; publishing core device points")

        self.systems = systems
        return systems

    def _zones_enabled(self, device: Device) -> bool:
        """Return whether Smart Home Zones are globally and explicitly enabled."""
        if not self.entry.options.get(CONF_ENABLE_SMART_HOME_ZONE, True):
            return False
        # Missing means an existing entry has not completed migration. Fail
        # closed until the user saves an explicit local device selection.
        selected_devices = self.entry.options.get(CONF_SMART_HOME_ZONE_DEVICE_IDS)
        return isinstance(selected_devices, list) and device.id in selected_devices

    async def _update_zone_metadata(self, device: Device) -> None:
        try:
            device.zones = await self.get_zones(device)
        except (TimeoutError, ClientConnectionError, ClientResponseError, ValueError) as err:
            if isinstance(err, ClientResponseError) and err.status == HTTPStatus.UNAUTHORIZED:
                raise
            _LOGGER.warning("Zone data unavailable for %s: %s", device.id, type(err).__name__)
            return
        device.zones_fresh = True

    async def get_notifications(self, system: System) -> list[Notification]:
        """Return all active notifications by system id."""
        _LOGGER.debug("Fetch notifications for system %s", system.id)
        resp = await self._request(
            "get",
            f"systems/{system.id}/notifications/active?page=1&itemsPerPage=99",
            headers=self.header, optional=True,
        )
        resp.raise_for_status()
        data = await resp.json()

        return [Notification(notification) for notification in data["notifications"]]

    def _apply_subscription_metadata(self, system: System) -> None:
        cached = self._subscriptions.get(system.id)
        if cached is None:
            return
        fetched_at, expires = cached
        system.premium_manage = expires is not None
        system.subscription_fresh = (
            monotonic() - fetched_at < _SUBSCRIPTION_CACHE_SECONDS
            and (expires is None or datetime.now(timezone.utc) < expires)
        )

    async def _update_subscription_metadata(self, system: System) -> None:
        if system.subscription_fresh or monotonic() < self._subscription_retry_at.get(system.id, 0):
            return
        try:
            await self._fetch_subscription_metadata(system.id)
        except (TimeoutError, ClientConnectionError, ClientResponseError, ValueError) as err:
            if isinstance(err, ClientResponseError) and err.status in (
                HTTPStatus.UNAUTHORIZED,
                HTTPStatus.FORBIDDEN,
            ):
                self._invalidate_subscription_cache(system.id)
                system.premium_manage = False
                system.subscription_fresh = False
                if err.status == HTTPStatus.UNAUTHORIZED:
                    raise
            self._subscription_retry_at[system.id] = monotonic() + _METADATA_RETRY_SECONDS
            _LOGGER.warning("Subscription metadata unavailable for %s: %s", system.id, type(err).__name__)
            return
        self._apply_subscription_metadata(system)

    async def _fetch_subscription_metadata(self, system_id: str, *, interactive=False) -> None:
        _LOGGER.debug("Fetch subscriptions for system %s", system_id)
        response = await self._request(
            "get", f"systems/{system_id}/subscriptions",
            optional=not interactive, interactive=interactive,
        )
        try:
            response.raise_for_status()
        except ClientResponseError as err:
            if err.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
                self._invalidate_subscription_cache(system_id)
            raise
        payload = await response.json()
        expirations = []
        for raw in payload.get("subscriptions", ()):
            subscription = Subscription(raw)
            if subscription.type != "manage":
                continue
            try:
                expiration = subscription.valid_until
            except (KeyError, ValueError, TypeError):
                continue
            if expiration.tzinfo is not None and expiration > datetime.now(timezone.utc):
                expirations.append(expiration)
        self._subscriptions[system_id] = (monotonic(), max(expirations, default=None))
        self._subscription_retry_at.pop(system_id, None)

    async def _authorize_parameter_write(self, system_id: str | None) -> None:
        if self.writable_without_subscription:
            return
        if system_id is None:
            raise PermissionError("myUplink write has no verified owning system")
        cached = self._subscriptions.get(system_id)
        if (
            cached is None or monotonic() - cached[0] >= _COMMAND_AUTH_MAX_AGE
            or cached[1] is None or datetime.now(timezone.utc) >= cached[1]
        ):
            await self._fetch_subscription_metadata(system_id, interactive=True)
            cached = self._subscriptions[system_id]
        self._check_parameter_write_authorization(system_id)

    def _check_parameter_write_authorization(self, system_id: str | None) -> None:
        if self.writable_without_subscription:
            return
        cached = self._subscriptions.get(system_id) if system_id else None
        if (
            cached is None or monotonic() - cached[0] >= _COMMAND_AUTH_MAX_AGE
            or cached[1] is None or datetime.now(timezone.utc) >= cached[1]
        ):
            raise PermissionError("No current myUplink manage subscription for this write")

    def _system_id_for_device(self, device_id: str) -> str | None:
        return next(
            (system.id for system in self.systems if any(d.id == device_id for d in system.devices)),
            None,
        )

    def _invalidate_subscription_cache(self, system_id: str) -> None:
        """Forget cached authorization and its derived system flags."""
        self._subscriptions.pop(system_id, None)
        self._subscription_retry_at.pop(system_id, None)
        for system in self.systems:
            if system.id == system_id:
                system.premium_manage = False
                system.subscription_fresh = False

    def _invalidate_authorization(self, response: ClientResponse, system_id: str | None) -> None:
        if system_id and response.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
            self._invalidate_subscription_cache(system_id)

    async def get_smart_home_mode(self, system: System) -> str:
        """Return smart home mode by system id."""
        _LOGGER.debug("Fetch smart home mode for system %s", system.id)
        resp = await self._request(
            "get", f"systems/{system.id}/smart-home-mode"
        )
        resp.raise_for_status()
        data = await resp.json()

        return data["smartHomeMode"]

    async def put_smart_home_mode(self, system_id, value: str) -> bool:
        """Set the smart home mode for a system."""
        _LOGGER.debug(
            "Put smart home mode for system %s with value %s",
            system_id,
            value,
        )
        resp = await self._request(
            "put",
            f"systems/{system_id}/smart-home-mode",
            data=json.dumps({"smartHomeMode": value}),
            headers={"Content-Type": "application/json-patch+json"},
        )
        self._invalidate_authorization(resp, system_id)
        resp.raise_for_status()
        if resp.status == 200:
            data = await resp.json()
            return (
                "payload" in data
                and "state" in data["payload"]
                and data["payload"]["state"] == "ok"
            )

        return False

    async def get_device(self, device_id: str) -> Device:
        """Return a device by id."""
        _LOGGER.debug("Fetch device with id %s", device_id)
        resp = await self._request("get", f"devices/{device_id}")
        resp.raise_for_status()
        return Device(await resp.json(), self)

    def _apply_firmware_metadata(self, device: Device) -> None:
        cached = self._firmware_cache.get(device.id)
        if cached is None:
            return
        listed_revision, expires, observed_at, firmware_info = cached
        device.firmware_info = firmware_info
        device.firmware_fetched_at = observed_at
        device.firmware_fresh = (
            listed_revision == device.current_firmware_version and monotonic() < expires
        )

    async def update_firmware_metadata(self, device: Device) -> None:
        """Fetch firmware on cache miss, expiry, or a changed listed revision."""
        revision = device.current_firmware_version
        if device.firmware_fresh or monotonic() < self._firmware_retry_at.get(device.id, 0):
            return

        try:
            firmware_info = await self.get_firmware_info(device)
        except (TimeoutError, ClientConnectionError, ClientResponseError, ValueError) as err:
            if isinstance(err, ClientResponseError) and err.status == HTTPStatus.UNAUTHORIZED:
                raise
            self._firmware_retry_at[device.id] = monotonic() + _METADATA_RETRY_SECONDS
            _LOGGER.warning("Firmware metadata unavailable for %s: %s", device.id, type(err).__name__)
            return

        observed_at = datetime.now(timezone.utc)
        self._firmware_retry_at.pop(device.id, None)
        self._firmware_cache[device.id] = (
            revision, monotonic() + self._firmware_cache_seconds, observed_at, firmware_info
        )
        device.firmware_fresh = True
        device.firmware_fetched_at = observed_at
        device.firmware_info = firmware_info

    async def get_firmware_info(self, device: Device) -> FirmwareInfo:
        """Return firmware info for a device."""
        _LOGGER.debug("Fetch firmware info for device %s", device.id)
        resp = await self._request(
            "get", f"devices/{device.id}/firmware-info", headers=self.header, optional=True
        )
        resp.raise_for_status()
        return FirmwareInfo(await resp.json())

    async def get_parameters(self, device: Device) -> list[Parameter]:
        """Return parameters info for a device."""
        _LOGGER.debug("Fetch parameters for device %s", device.id)
        parameter_filters = []

        if len(self.parameter_whitelist) == 0:
            parameter_filters.append([])
            if len(self.additional_parameter) > 0:
                parameter_filters.append(self.additional_parameter)
        else:
            parameter_filters.append(
                [*self.parameter_whitelist, *self.additional_parameter]
            )

        unique_parameters = {}
        seen = set()

        for parameter_filter in parameter_filters:
            query_parameters = {}
            if len(parameter_filter) > 0:
                query_parameters["parameters"] = ",".join(
                    str(parameter_id) for parameter_id in parameter_filter
                )

            resp = await self._request(
                "get",
                f"devices/{device.id}/points",
                headers=self.header,
                params=query_parameters,
            )
            resp.raise_for_status()
            parameters_data = await resp.json()

            for parameter_data in parameters_data:
                unique_key = (
                    parameter_data["parameterId"],
                    parameter_data["parameterName"],
                )

                if unique_key not in seen:
                    seen.add(unique_key)
                    unique_parameters[unique_key] = Parameter(parameter_data, device)

        return list(unique_parameters.values())

    async def get_zones(self, device: Device) -> list[Zone]:
        """Return all smart home zones for a device."""
        _LOGGER.debug("Fetch zones for device %s", device.id)
        resp = await self._request(
            "get", f"devices/{device.id}/smart-home-zones", headers=self.header, optional=True
        )
        resp.raise_for_status()
        return [Zone(zone, device) for zone in await resp.json()]

    async def patch_parameter(self, device_id, parameter_id: str, value: Any) -> bool:
        """Update the value of a parameter for a device."""
        system_id = self._system_id_for_device(device_id)
        await self._authorize_parameter_write(system_id)
        _LOGGER.debug(
            "Patch parameter %s for device %s with value %s",
            parameter_id,
            device_id,
            value,
        )
        resp = await self._request(
            "patch",
            f"devices/{device_id}/points",
            data=json.dumps({parameter_id: value}),
            headers={"Content-Type": "application/json-patch+json"},
            preflight=lambda: self._check_parameter_write_authorization(system_id),
        )
        self._invalidate_authorization(resp, system_id)
        resp.raise_for_status()
        return resp.status == 200

    async def patch_zone_property(
        self, device_id, zone_id: str, property_name: str, value: str
    ) -> bool:
        """Update the value of a zone property for a device."""
        system_id = self._system_id_for_device(device_id)
        await self._authorize_parameter_write(system_id)
        _LOGGER.debug(
            "Patch property %s for zone %s of device %s with value %s",
            property_name,
            zone_id,
            device_id,
            value,
        )
        resp = await self._request(
            "patch",
            f"devices/{device_id}/zones/{zone_id}",
            data=json.dumps({property_name: value}),
            headers={"Content-Type": "application/json-patch+json"},
            preflight=lambda: self._check_parameter_write_authorization(system_id),
        )
        self._invalidate_authorization(resp, self._system_id_for_device(device_id))
        resp.raise_for_status()
        return 200 <= resp.status < 300

    def parse_int_keys(self, dct):
        """Parse object keys into integers."""
        rval = {}
        for key, val in dct.items():
            try:
                # Convert the key to an integer
                int_key = int(key)
                # Assign value to the integer key in the new dict
                rval[int_key] = val
            except ValueError:
                # Couldn't convert key to an integer; Use original key
                rval[key] = val
        return rval
