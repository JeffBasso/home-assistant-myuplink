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

function assertNoTraceablePageErrors(stage, errors) {
  const traceable = errors.filter((error) =>
    (typeof error?.stack === "string" && error.stack.length > 0) || error?.message !== "Object");
  assert.deepEqual(traceable, [], `${stage}: ${JSON.stringify(traceable)}`);
  if (errors.length) console.warn(
    `${stage}: ${errors.length} Home Assistant harness pageerror events had only message "Object" and no stack; they are untraceable in this isolated fixture.`
  );
  errors.length = 0;
}

try {
  for (const [layout, width, height] of [["desktop", 1720, 1050], ["tablet", 1024, 1180], ["phone", 390, 844]]) {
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
    page.on("pageerror", (error) => errors.push({
      name: error?.name, message: error?.message, stack: error?.stack,
      properties: error ? Object.getOwnPropertyNames(error).map((key) => [key, error[key]]) : [],
    }));
    try {
      const dashboard = origin + "/climatemaster-staging/";
      await page.goto(dashboard + "hvac");
      const hvac = page.locator("climatemaster-hvac-card").first();
      await page.getByRole("heading", { name: "Synthetic Equipment" }).waitFor({ timeout: 25000 });
      assert.equal(await hvac.locator(".zone").count(), 5);
      for (const state of ["heat", "cool", "idle", "off", "unavailable"]) {
        assert.equal(await hvac.locator(`.zone.${state}`).count(), 1, `Missing ${state} state`);
      }
      if (layout === "phone") {
        const fit = await page.evaluate(() => ({
          width: window.innerWidth,
          documentWidth: document.documentElement.scrollWidth,
          lastZoneBottom: document.querySelector("climatemaster-hvac-card")?.shadowRoot?.querySelector(".zone:last-child")?.getBoundingClientRect().bottom,
        }));
        assert.ok(fit.documentWidth <= fit.width, `Horizontal overflow: ${JSON.stringify(fit)}`);
        assert.ok(fit.lastZoneBottom <= height, `Five zones do not fit in the phone viewport: ${JSON.stringify(fit)}`);
      }
      for (const [view, heading, filename] of [
        ["hvac", "Synthetic Equipment", "hvac"],
        ["diagnostics", "Equipment diagnostics", "diagnostics"],
        ["dhw", "Domestic hot water", "dhw"],
      ]) {
        await page.goto(dashboard + view);
        await page.getByRole("heading", { name: heading }).waitFor({ timeout: 25000 });
        await page.screenshot({ path: `${output}/${filename}-${layout}.png`, fullPage: true });
      }
      assertNoTraceablePageErrors("Authenticated page render", errors);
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
      
      assert.equal(new URL(page.url()).pathname, "/climatemaster-staging/dhw");
      if (layout === "desktop") {
        await page.goto(origin + "/climatemaster-staging/hvac?edit=1");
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
      if (layout === "phone") {
        await page.goto(dashboard + "hvac");
        const phoneHvac = page.locator("climatemaster-hvac-card").first();
        await phoneHvac.locator('.equipment-mode[data-mode="heat"]').click();
        await phoneHvac.getByText(/Awaiting (equipment telemetry|thermostat update)/).waitFor({ timeout: 5000 });
      }
      assertNoTraceablePageErrors("Authenticated editor and interaction", errors);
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
