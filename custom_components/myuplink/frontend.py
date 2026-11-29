"""Register the integration-shipped ClimateMaster Lovelace card."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import DOMAIN as FRONTEND_DOMAIN, add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_CARD_REGISTERED = f"{DOMAIN}_climatemaster_card_registered"
_CARD_URL = f"/{DOMAIN}/climatemaster-hvac-card-1.8.6-beta.4.js"
_CARD_PATH = Path(__file__).parent / "frontend" / "climatemaster_hvac_card.js"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve and load the ClimateMaster card once per Home Assistant process."""
    if FRONTEND_DOMAIN not in hass.config.components or hass.data.get(_CARD_REGISTERED):
        return

    await hass.http.async_register_static_paths(
        [StaticPathConfig(_CARD_URL, str(_CARD_PATH), cache_headers=True)]
    )
    add_extra_js_url(hass, _CARD_URL)
    hass.data[_CARD_REGISTERED] = True
