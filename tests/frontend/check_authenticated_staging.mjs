import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const { chromium } = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE));
const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const { origin, token } = JSON.parse(Buffer.concat(chunks).toString());
const output = "artifacts/authenticated-staging";
await mkdir(output, { recursive: true });
const browser = await chromium.launch();

try {
  for (const [layout, width, height] of [["desktop", 1440, 1050], ["mobile", 390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.route("**/*", (route) => {
      const url = new URL(route.request().url());
      return url.origin === origin ? route.continue() : route.abort();
    });
    await page.addInitScript(({ origin, token }) => {
      if (location.origin !== origin) return;
      localStorage.setItem("hassTokens", JSON.stringify({
        hassUrl: origin, access_token: token, expires_in: 1800, expires: Date.now() + 1800000,
      }));
      localStorage.setItem("selectedLanguage", "en");
    }, { origin, token });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("websocket", (socket) => socket.on("framereceived", ({ payload }) => {
      try {
        const message = JSON.parse(payload);
        if (message.type === "result" && !message.success) errors.push(message.error?.code || "WebSocket result failed");
      } catch {
        // Ignore non-JSON frames.
      }
    }));
    try {
      await page.goto(origin + "/climatemaster-staging/staging");
      await page.getByRole("heading", { name: "Synthetic Equipment" }).waitFor({ timeout: 25000 });
      await page.getByRole("heading", { name: "Equipment diagnostics" }).waitFor();
      await page.getByRole("heading", { name: "Simulated water heater" }).waitFor();
      const hvac = page.locator("climatemaster-hvac-card").first();
      assert.equal(await hvac.locator(".zone").count(), 1);
      assert.match(await page.locator("climatemaster-hvac-card").last().locator(".status").innerText(), /stale or unavailable/i);
      const editors = await page.evaluate(async () => {
        const element = document.querySelector("home-assistant");
        const results = [];
        for (const type of ["climatemaster-hvac-card", "climatemaster-diagnostics-card", "climatemaster-dhw-card"]) {
          const entry = window.customCards.find((card) => card.type === type);
          const editor = customElements.get(type).getConfigElement();
          editor.setConfig({});
          editor.hass = element.hass;
          results.push(Boolean(entry && editor.querySelector("ha-form")?.schema.length));
        }
        return results;
      });
      assert.deepEqual(editors, [true, true, true]);
      await page.screenshot({ path: `${output}/${layout}.png`, fullPage: true });
      assert.equal(new URL(page.url()).pathname, "/climatemaster-staging/staging");
      if (layout === "desktop") {
        await page.goto(origin + "/climatemaster-staging/staging?edit=1");
        await page.getByRole("button", { name: "Add card", exact: true }).click({ timeout: 10000 });
        await page.locator('hui-dialog-create-card ha-tab-group-tab[panel="card"]').click();
        const picker = page.locator("hui-card-picker");
        await picker.locator("ha-input-search").evaluate((search) => {
          search.value = "ClimateMaster";
          search.dispatchEvent(new InputEvent("input", { bubbles: true, composed: true }));
        }, undefined, { timeout: 10000 });
        for (const name of ["ClimateMaster HVAC", "ClimateMaster Diagnostics", "ClimateMaster Domestic Hot Water"]) {
          await picker.getByText(name, { exact: true }).waitFor({ timeout: 10000 });
        }
        await picker.getByText("ClimateMaster HVAC", { exact: true })
          .locator("xpath=preceding-sibling::div[@class='overlay'][1]").click({ timeout: 10000 });
        await page.locator("climatemaster-hvac-card-editor ha-form").waitFor({ timeout: 10000 });
        await page.screenshot({ path: `${output}/native-card-editor.png`, fullPage: true });
      }
      if (layout === "mobile") {
        await hvac.locator(".mode-select").selectOption("heat");
        await hvac.getByText(/Awaiting (equipment telemetry|thermostat update)/).waitFor({ timeout: 5000 });
      }
    } catch (error) {
      console.error(JSON.stringify({ layout, path: new URL(page.url()).pathname, errors,
        body: (await page.locator("body").innerText()).slice(0, 300) }));
      throw error;
    } finally {
      await page.close();
    }
  }
} finally {
  await browser.close();
}
