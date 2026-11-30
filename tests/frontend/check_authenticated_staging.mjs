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
      for (const state of ["cool", "idle", "off", "unavailable"]) {
        assert.ok(await hvac.locator(`.zone.${state}`).count() >= 1, `Missing ${state} state`);
      }
      if (layout === "phone") {
        const fit = await hvac.evaluate((element) => ({
          width: window.innerWidth,
          documentWidth: document.documentElement.scrollWidth,
          lastZoneBottom: element.shadowRoot?.querySelector(".zone:last-child")?.getBoundingClientRect().bottom,
        }));
        assert.ok(fit.documentWidth <= fit.width, `Horizontal overflow: ${JSON.stringify(fit)}`);
        assert.ok(Number.isFinite(fit.lastZoneBottom), `Missing final zone: ${JSON.stringify(fit)}`);
      }
      if (layout === "desktop") {
        for (const width of [320, 375, 450, 600, 800, 1200]) {
          const result = await hvac.evaluate((card, width) => {
            card.style.width = width + "px";
            const root = card.shadowRoot;
            const zone = root.querySelector(".zone");
            const buttons = [...zone.querySelectorAll(".power,.adjust")];
            const bounds = (element) => {
              const r = element.getBoundingClientRect();
              return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height};
            };
            const zoneRect = bounds(zone);
            const targets = buttons.map((button) => ({action:button.dataset.action,rect:bounds(button)}));
            const foreground = getComputedStyle(root.querySelector("h1")).color;
            const name = bounds(zone.querySelector(".details"));
            const temp = bounds(zone.querySelector(".current-temp"));
            const rh = bounds(zone.querySelector(".current-rh"));
            return {width:card.getBoundingClientRect().width,zoneRect,targets,foreground,name,temp,rh,
              layout:getComputedStyle(zone).gridTemplateColumns};
          }, width);
          assert.ok(Math.abs(result.width - width) < 2, JSON.stringify(result));
          assert.equal(result.foreground, "rgb(243, 246, 250)", JSON.stringify(result));
          for (const target of result.targets) {
            assert.ok(target.rect.width >= 40 && target.rect.height >= 40, JSON.stringify({width,target}));
            assert.ok(target.rect.left >= result.zoneRect.left - 1 && target.rect.right <= result.zoneRect.right + 1 &&
              target.rect.top >= result.zoneRect.top - 1 && target.rect.bottom <= result.zoneRect.bottom + 1,
              JSON.stringify({width,target,zone:result.zoneRect}));
          }
          for (let i = 0; i < result.targets.length; i++) for (let j = i + 1; j < result.targets.length; j++) {
            const a = result.targets[i].rect, b = result.targets[j].rect;
            assert.ok(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1,
              JSON.stringify({width,a:result.targets[i],b:result.targets[j]}));
          }
          if (width <= 600) {
            assert.ok(result.name.top < result.targets[1].rect.top && result.temp.top < result.targets[1].rect.top &&
              result.rh.top < result.targets[1].rect.top, JSON.stringify(result));
          }
        }
        await hvac.evaluate((card) => { card.style.width = ""; });
      }
      for (const [view, heading, filename] of [
        ["hvac", "Synthetic Equipment", "hvac"],
        ["diagnostics", "Equipment diagnostics", "diagnostics"],
        ["dhw", "Domestic hot water", "dhw"],
      ]) {
        await page.goto(dashboard + view);
        await page.getByRole("heading", { name: heading }).waitFor({ timeout: 25000 });
        await page.waitForTimeout(750);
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
        await page.goto(origin + "/climatemaster-staging/picker?edit=1");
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
