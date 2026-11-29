/* ClimateMaster HVAC read-only Lovelace card.
 * Entity selection is explicit until the Equipment Model exposes verified membership.
 */
const CARD_TYPE = "climatemaster-hvac-card";
const MAX_STALE_MS = 25 * 60 * 1000;

class ClimateMasterHvacCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  static getConfigElement() {
    return document.createElement("climatemaster-hvac-card-editor");
  }

  static getStubConfig() {
    return { name: "ClimateMaster HVAC", zones: [] };
  }

  setConfig(config) {
    if (!config || !Array.isArray(config.zones)) {
      throw new Error("Set up this card with one or more climate entities.");
    }
    this._config = { name: "ClimateMaster HVAC", ...config };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return Math.max(4, (this._config?.zones?.length || 1) + 2);
  }

  _state(entityId) {
    return entityId && this._hass?.states?.[entityId];
  }

  _fresh(state) {
    const stamp = state?.last_reported || state?.last_updated;
    const age = stamp ? Date.now() - Date.parse(stamp) : Infinity;
    return Number.isFinite(age) && age >= -60000 && age <= MAX_STALE_MS;
  }

  _escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
    );
  }

  _metric(entityId, numeric = false) {
    const state = this._state(entityId);
    if (!state || !this._fresh(state) || ["unknown", "unavailable"].includes(state.state)) {
      return null;
    }
    if (!numeric) return state.state;
    const value = Number(state.state);
    return Number.isFinite(value) ? value : null;
  }

  _modeLabel(value) {
    const normalized = String(value || "").toLowerCase();
    if (["heat", "heating"].includes(normalized)) return "Heat";
    if (["cool", "cooling"].includes(normalized)) return "Cool";
    if (["off", "idle"].includes(normalized)) return normalized === "off" ? "Off" : "Idle";
    return value || "—";
  }

  _render() {
    if (!this._config || !this._hass) return;
    const cfg = this._config;
    const zones = cfg.zones || [];
    const equipState = this._state(cfg.availability_entity);
    const equipFresh = !cfg.availability_entity || this._fresh(equipState);
    const online = cfg.availability_entity
      ? equipFresh && equipState?.state === "on"
      : zones.some((id) => this._fresh(this._state(id)));
    const modeValue = this._metric(cfg.mode_entity);
    const mode = modeValue === null ? "—" : this._modeLabel(modeValue);
    const capacityValue = this._metric(cfg.capacity_entity, true);
    const capacityUnit = this._state(cfg.capacity_entity)?.attributes?.unit_of_measurement;
    const capacity = capacityValue !== null && capacityUnit === "%" &&
      capacityValue >= 0 && capacityValue <= 100 ? Math.round(capacityValue) : null;
    const fanValue = this._metric(cfg.fan_entity, true);
    const fanText = fanValue === null
      ? (this._metric(cfg.fan_entity) === null ? "—" : this._metric(cfg.fan_entity))
      : (fanValue > 0 ? "Running" : "Stopped");

    const rows = zones.map((id) => {
      const s = this._state(id);
      const a = s?.attributes || {};
      const stale = !this._fresh(s);
      const available = Boolean(s) && !["unknown", "unavailable"].includes(s.state);
      const name = a.friendly_name || id;
      const current = Number.isFinite(Number(a.current_temperature))
        ? Number(a.current_temperature) : null;
      const humidity = Number.isFinite(Number(a.current_humidity))
        ? Number(a.current_humidity) : null;
      const target = Number.isFinite(Number(a.temperature))
        ? Number(a.temperature) : null;
      const action = String(a.hvac_action || "").toLowerCase();
      const operating = s?.state !== "off" && action === "heating" ? "heat" :\n        s?.state !== "off" && action === "cooling" ? "cool" : "";
      const zoneMode = this._modeLabel(s?.state);
      const status = !available ? "Unavailable" : stale ? "Stale data" :
        operating ? (operating === "heat" ? "Heating" : "Cooling") :
        s.state === "off" ? "Off" : "Idle";
      const tempUnit = a.temperature_unit || "°";
      const detail = (entity) => {
        const event = new CustomEvent("hass-more-info", {
          bubbles: true, composed: true, detail: { entityId: entity },
        });
        this.dispatchEvent(event);
      };
      return `<button class="zone ${!available || stale ? "muted" : operating}" data-entity="${this._escape(id)}"
          aria-label="${this._escape(name)}, ${status}. Open thermostat details">
        <span class="zone-name"><ha-icon icon="mdi:thermostat" aria-hidden="true"></ha-icon>${this._escape(name)}</span>
        <span class="status" title="${this._escape(status)}"><i class="${operating && !stale ? "pulse" : ""}"></i>${this._escape(status)}</span>
        <span class="reading room-temp"><b>${current === null || stale ? "—" : current + tempUnit}</b><small>Room</small></span>
        <span class="reading humidity"><b>${humidity === null || stale ? "—" : humidity + "%"}</b><small>RH</small></span>
        <span class="reading setpoint"><b>${target === null || stale ? "—" : target + tempUnit}</b><small>Setpoint</small></span>
        <span class="mode">${this._escape(zoneMode)}</span>
      </button>`;
    }).join("");

    this.shadowRoot.innerHTML = `<style>${ClimateMasterHvacCard.styles}</style>
      <ha-card>
        <header><h1>${this._escape(cfg.name)}</h1>
          <span class="health ${online ? "online" : ""}">${online ? "Online" : "Unavailable"}</span>
        </header>
        <section class="summary" aria-label="Equipment status">
          <div><ha-icon icon="mdi:thermostat"></ha-icon><span><b>${this._escape(mode)}</b><small>Unit mode</small></span></div>
          <div><ha-icon icon="mdi:fan"></ha-icon><span><b>${this._escape(fanText)}</b><small>Central fan</small></span></div>
          <div><i class="gauge" style="--capacity:${capacity ?? 0}%"></i><span><b>${capacity === null ? "—" : capacity + "%"}</b><small>Utilization</small></span></div>
        </section>
        <div class="labels"><span>Zone</span><span>Activity</span><span>Temp</span><span>RH</span><span>Setpoint</span><span>Mode</span></div>
        <section class="zones">${rows || '<p class="empty">Choose the associated thermostat entities in the card editor.</p>'}</section>
        <footer>Read only · Select a zone for its native thermostat details</footer>
      </ha-card>`;
    this.shadowRoot.querySelectorAll(".zone").forEach((button) =>
      button.addEventListener("click", () => {
        this.dispatchEvent(new CustomEvent("hass-more-info", {
          bubbles: true, composed: true, detail: { entityId: button.dataset.entity },
        }));
      })
    );
  }

  static get styles() {
    return `
      :host{display:block;color:var(--primary-text-color);--edge:var(--divider-color,#344653);font-variant-numeric:tabular-nums}
      ha-card{padding:clamp(10px,2vw,18px);background:var(--ha-card-background,var(--card-background-color,#0c1721))}
      header,.summary,.summary>div{display:flex;align-items:center}
      header{justify-content:space-between;gap:8px;margin-bottom:10px}
      h1{font-size:clamp(19px,3vw,25px);line-height:1.2;margin:0}
      .health{font-size:12px;color:var(--secondary-text-color)}.health:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:#89939c;margin-right:6px}.health.online:before{background:#49c982}
      .summary{min-height:54px;border:1px solid var(--edge);border-radius:12px;margin-bottom:8px;background:var(--secondary-background-color,rgba(255,255,255,.035))}
      .summary>div{flex:1;justify-content:center;gap:7px;padding:6px;min-width:0}.summary>div+div{border-left:1px solid var(--edge)}
      .summary ha-icon{--mdc-icon-size:21px;color:var(--secondary-text-color)}
      b,small{display:block}small{font-size:10px;color:var(--secondary-text-color);margin-top:2px}.summary b{font-size:13px}
      .gauge{width:21px;height:21px;flex:none;border-radius:50%;background:conic-gradient(#60c999 var(--capacity),#46515a 0);position:relative}
      .gauge:after{content:"";position:absolute;inset:4px;border-radius:50%;background:var(--card-background-color,#0c1721)}
      .labels,.zone{display:grid;grid-template-columns:minmax(120px,1.3fr) minmax(78px,.8fr) repeat(3,minmax(68px,.65fr)) minmax(55px,.5fr);align-items:center;gap:7px}
      .labels{padding:3px 10px;color:var(--secondary-text-color);font-size:11px}
      .zone{width:100%;text-align:left;font:inherit;color:inherit;border:1px solid var(--edge);border-radius:10px;background:var(--secondary-background-color,rgba(255,255,255,.035));padding:8px 10px;margin:0 0 5px;cursor:pointer;min-height:54px}
      .zone:focus-visible{outline:2px solid var(--primary-color)}
      .zone-name{display:flex;align-items:center;gap:7px;font-weight:600;overflow-wrap:anywhere}.zone-name ha-icon{color:var(--secondary-text-color);--mdc-icon-size:19px}
      .status{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--secondary-text-color)}
      .status i{width:7px;height:7px;border-radius:50%;background:#9099a2;flex:none}
      .zone.heat .status i{background:#ed655f}.zone.cool .status i{background:#44bde9}
      .zone.muted{opacity:.7}.zone.heat .status{color:#ed817b}.zone.cool .status{color:#6ccdf1}
      .pulse{animation:cm-pulse 2s ease-in-out infinite}
      .reading b{font-size:16px}.reading small{font-size:10px}.mode{font-size:12px;color:var(--secondary-text-color)}
      footer{font-size:10px;color:var(--secondary-text-color);padding:3px 2px}
      .empty{color:var(--secondary-text-color);padding:10px}
      @keyframes cm-pulse{0%,100%{box-shadow:0 0 1px #ef6b64}50%{box-shadow:0 0 7px #ef6b64}}
      @media(prefers-reduced-motion:reduce){.pulse{animation:none}}
      @media(max-width:600px){.labels{display:none}.zone{grid-template-columns:minmax(78px,1fr) 42px minmax(45px,.55fr);gap:3px 5px;padding:4px 6px}
        .zone-name{grid-area:1/1}.status{grid-area:1/2/2/4;justify-self:end;font-size:10px}.room-temp{grid-area:2/1}.humidity{grid-area:2/2}.setpoint{grid-area:2/3}
        .reading{display:flex;align-items:baseline;gap:4px}.reading b{font-size:15px}.reading small{font-size:9px}
        .summary>div{gap:3px;padding:4px 2px}.summary ha-icon{--mdc-icon-size:16px}.summary b{font-size:11px}.summary small{font-size:9px}
      }
    `;
  }
}

class ClimateMasterHvacCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
  }

  _render() {
    if (!this._config) return;
    if (!this._form) {
      this.innerHTML = '<ha-form></ha-form>';
      this._form = this.querySelector("ha-form");
      this._form.addEventListener("value-changed", (event) => {
        this.dispatchEvent(new CustomEvent("config-changed", {
          bubbles: true, composed: true,
          detail: { config: { ...this._config, ...event.detail.value } },
        }));
      });
    }
    this._form.hass = this._hass;
    this._form.data = {
      name: this._config.name || "ClimateMaster HVAC",
      zones: this._config.zones || [],
      availability_entity: this._config.availability_entity || "",
      mode_entity: this._config.mode_entity || "",
      fan_entity: this._config.fan_entity || "",
      capacity_entity: this._config.capacity_entity || "",
    };
    this._form.schema = [
      { name: "name", selector: { text: {} } },
      { name: "zones", selector: { entity: { multiple: true, domain: "climate" } } },
      { name: "availability_entity", selector: { entity: { domain: "binary_sensor" } } },
      { name: "mode_entity", selector: { entity: { domain: "sensor" } } },
      { name: "fan_entity", selector: { entity: { domain: "sensor" } } },
      { name: "capacity_entity", selector: { entity: { domain: "sensor" } } },
    ];
    this._form.computeLabel = (schema) => ({
      name: "Equipment name",
      zones: "Thermostat zones",
      availability_entity: "Equipment availability (optional)",
      mode_entity: "Native unit mode sensor (optional)",
      fan_entity: "Actual fan telemetry (optional)",
      capacity_entity: "Native unit capacity in percent (optional)",
    })[schema.name];
  }
}

if (!customElements.get(CARD_TYPE)) customElements.define(CARD_TYPE, ClimateMasterHvacCard);
if (!customElements.get("climatemaster-hvac-card-editor")) {
  customElements.define("climatemaster-hvac-card-editor", ClimateMasterHvacCardEditor);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TYPE)) {
  window.customCards.push({
    type: CARD_TYPE,
    name: "ClimateMaster HVAC",
    description: "Compact read-only equipment status and thermostat zones.",
  });
}
