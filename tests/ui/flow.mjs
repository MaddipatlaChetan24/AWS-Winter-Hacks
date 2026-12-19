// Clicks through the whole page in headless Chrome against tests/ui/fake_api.py.
// Usage: node tests/ui/flow.mjs "$PWD"   (Chrome path can be set with CHROME=...)
import puppeteer from "puppeteer-core";
const ROOT = process.argv[2];
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const browser = await puppeteer.launch({executablePath: CHROME, headless: true});
const page = await browser.newPage();
const errors = [], checks = [];
const ok = (name, cond, info = "") => checks.push(`${cond ? "PASS" : "FAIL"} ${name}${cond ? "" : "  -> " + JSON.stringify(info)}`);
page.on("pageerror", e => errors.push(e.message));
page.on("console", m => m.type() === "error" && errors.push(m.text()));
page.on("dialog", d => d.accept());
await page.setViewport({width: 400, height: 900});
await page.emulateMediaFeatures([{name: "prefers-reduced-motion", value: "reduce"}]);
await page.goto("http://127.0.0.1:8765/");
await page.evaluate(() => { localStorage.clear(); return fetch("/__reset"); });
await page.reload();
const idle = () => page.waitForFunction(() => !document.querySelector("#go").disabled, {timeout: 10000});
const texts = sel => page.$$eval(sel, els => els.map(e => e.textContent));
const status = () => page.$eval("#status", e => e.textContent);

// preferences agent
await page.type("#wish", "I love Todi, max 3 a day, lunch 1 to 2");
await page.click("#fill"); await idle();
const vals = await page.evaluate(() => ["ragas", "max", "meal_from", "meal_to"].map(i => document.getElementById(i).value));
ok("prefs agent fills form", JSON.stringify(vals) === JSON.stringify(["Todi", "3", "13:00", "14:00"]), vals);
ok("prefs agent message stays visible", (await status()).startsWith("Preferences agent filled in"), await status());

// sample poster
await page.click("#sample"); await idle();
ok("sample poster read", (await texts(".poster .chip")).includes("5 concerts found"), await texts(".poster .chip"));
ok("flagged entry waits for review", (await texts("#review .card strong")).length === 1, await texts("#review .card strong"));
ok("tracker waits on you", (await texts("#flow .now strong"))[0] === "You confirm", await texts("#flow .now"));
ok("review shows the poster", (await page.$$("#review details img")).length === 1);

// two more posters, first one fails
await page.evaluate(() => fetch("/__fail"));
const input = await page.$("#files");
await input.uploadFile(`${ROOT}/frontend/sample-poster.jpg`, `${ROOT}/frontend/sample-poster.jpg`);
await idle();
const chips = await texts(".poster .chip");
ok("one failed poster does not stop the next", chips.some(c => c.startsWith("Failed: the AI service")) && chips.filter(c => c.endsWith("found")).length === 2, chips);
ok("failure is reported", (await status()).includes("could not be read. Use Retry"), await status());
const retry = await page.$$eval(".poster button", bs => bs.findIndex(b => b.textContent === "Retry"));
await (await page.$$(".poster button"))[retry].click(); await idle();
ok("retry succeeds", (await texts(".poster .chip")).filter(c => c.endsWith("found")).length === 3, await texts(".poster .chip"));

// confirm review entry and plan
await (await page.$$("#review .card button"))[0].click(); await idle();
ok("tracker finishes", (await page.$$("#flow .done")).length === 4);
ok("review cleared after confirm", (await page.$$("#review .card")).length === 0);
const plan = await texts("#plan > .card > div:nth-child(2)");
ok("plan built", plan.length >= 3, plan);
const why = await texts("#plan > .card .why");
ok("todi concert picked for its raga", why.some(w => w.includes("features Todi")), why);
ok("meal break respected", (await texts("#plan details .why")).some(r => r === "overlaps your meal break"), await texts("#plan details .why"));
ok("timeline drawn per day", (await page.$$(".timeline")).length === (await page.$$("#plan h3")).length);
ok("venue pair inputs shown", (await page.$$("#pairs input")).length === 3, (await page.$$("#pairs input")).length);
const wa = await page.$eval('a[href^="https://wa.me"]', a => decodeURIComponent(a.href.split("text=")[1]));
ok("whatsapp text lists the plan", wa.startsWith("My Margazhi plan") && wa.includes("Sample Artist F"), wa);
const ics = await page.$eval("a[download]", async a => (await (await fetch(a.href)).text()));
ok("calendar matches plan", (ics.match(/BEGIN:VEVENT/g) || []).length === plan.length, ics.length);

// pin a dropped concert
const droppedBefore = await texts("#plan details .card > div:first-child");
await page.$eval("#plan details", d => d.open = true);
await (await page.$$("#plan details button"))[0].click(); await idle();
const pinnedCard = await texts("#plan > .card.pinned > div:nth-child(2)");
ok("pinned dropped concert enters plan", pinnedCard.length === 1 && droppedBefore[0].includes(pinnedCard[0]), {droppedBefore, pinnedCard});

// reload restores everything
const before = await texts("#plan > .card > div:nth-child(2)");
await page.reload(); await idle();
const after = await texts("#plan > .card > div:nth-child(2)");
ok("plan survives reload", JSON.stringify(before) === JSON.stringify(after), {before, after});
ok("settings survive reload", (await page.$eval("#ragas", e => e.value)) === "Todi");

// one-tap favourite, then undo it
await page.$$eval("#tips-artists button", bs => bs.find(b => b.textContent.includes("Sample Artist C")).click()); await idle();
ok("suggested artist becomes a favourite", (await page.$eval("#artists", e => e.value)) === "Sample Artist C"
   && (await texts("#plan > .card .why")).some(w => w.includes("favourite artists")));
await page.$eval("#artists", e => { e.value = ""; }); await page.click("#go"); await idle();

// layout holds at every width
for (const width of [360, 768, 1024, 1440]) {
  await page.setViewport({width, height: 900});
  const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  ok(`no sideways scroll at ${width}px`, over <= 0, over);
  const names = await page.$$eval(".poster .name", els => els.map(e => Math.round(e.getBoundingClientRect().width)));
  ok(`poster names readable at ${width}px`, names.length > 0 && names.every(w => w >= 150), names);
}
await page.setViewport({width: 400, height: 900});

// theme toggle persists
ok("midnight theme by default", (await page.$eval("html", e => e.dataset.theme)) === "midnight");
await page.click("#theme");
await page.reload(); await idle();
ok("light theme remembered", (await page.$eval("html", e => e.dataset.theme)) === "daylight");
await page.click("#theme");

// week at a glance
const nPlan = (await page.$$("#plan > .card")).length, nDropped = (await page.$$("#plan details .card")).length;
await page.$$eval(".seg button", bs => bs.find(b => b.dataset.view === "week").click());
const shown = sel => page.$$eval(sel, els => els.filter(e => e.offsetParent !== null).length);
ok("week view shows every concert", (await shown(".blk")) === nPlan + nDropped, {blk: await shown(".blk"), nPlan, nDropped});
ok("week view hides tickets", (await shown("#plan > .card")) === 0);
await page.click(".blk.off");
ok("left-out block explains itself", (await status()).includes("Left out:"), await status());
await page.reload(); await idle();
ok("view choice remembered", (await shown(".week")) === 1);

// print: only the plan, as tickets
await page.emulateMediaType("print");
ok("print hides the page chrome", (await shown(".hero")) === 0 && (await shown("#add")) === 0 && (await shown(".week")) === 0);
ok("print shows every ticket", (await shown("#plan > .card")) === nPlan, await shown("#plan > .card"));
await page.emulateMediaType("screen");
await page.$$eval(".seg button", bs => bs.find(b => b.dataset.view === "list").click());

// installable, and the saved plan opens offline
const manifest = await page.evaluate(async () => (await fetch("manifest.webmanifest")).json());
const icons = await page.evaluate(async m => Promise.all(m.icons.map(async i => (await fetch(i.src)).status)), manifest);
ok("manifest and icons load", manifest.display === "standalone" && icons.every(s => s === 200), icons);
const sw = await page.evaluate(() => Promise.race([navigator.serviceWorker.ready.then(r => !!r.active),
  new Promise(r => setTimeout(() => r(false), 5000))]));
ok("service worker active", sw);
await page.reload(); await idle();  // let the worker control the page and cache it
const online = await texts("#plan > .card > div:nth-child(2)");
await page.setOfflineMode(true);
await page.reload(); await idle();
ok("saved plan opens offline", JSON.stringify(await texts("#plan > .card > div:nth-child(2)")) === JSON.stringify(online)
   && (await status()).startsWith("Offline"), {status: await status()});
await page.setOfflineMode(false);

// start over
await Promise.all([page.waitForNavigation(), page.click("#reset")]); await idle();
ok("start over clears", (await page.$$("#plan .card")).length === 0 && (await page.$$(".poster")).length === 0);

console.log(checks.join("\n"));
// one 502 is the simulated failure; failed loads while offline are expected
const unexpected = errors.filter(e => !e.includes("502") && !e.includes("ERR_INTERNET_DISCONNECTED") && !e.includes("Failed to fetch"));
console.log("JS ERRORS:", unexpected);
await browser.close();
process.exit(checks.some(c => c.startsWith("FAIL")) || unexpected.length ? 1 : 0);
