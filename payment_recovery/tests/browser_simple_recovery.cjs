// Offline UI regression test. Set PR_QA_PLAYWRIGHT and optionally PR_QA_CHROME.
const assert = require("node:assert/strict");
const path = require("node:path");
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT || "playwright");

function fixture() {
    window.__ = value => value;
    window.format_currency = value => "PKR " + Number(value).toLocaleString("en-US");
    const customers = ["Amber Stores", "Blue Market", "City Traders"].map((name, i) => ({
        name: "A" + i, customer: "C" + i, customer_name: name, priority: "Normal",
        outstanding_balance: 45000 - i * 12000, followup_status: ["Missed","Due Today","Upcoming"][i],
        next_followup_date: "2026-12-1" + (6 + i), last_payment_date: "2026-12-10", last_payment_amount: 8000
    }));
    const dashboard = window.dashboard = {customers, company: "Demo Company", date: "2026-12-17",
        currency: "PKR", summary: {total_outstanding: 99000, active_customers: 3, due_today: 1,
            missed_followups: 1, upcoming: 1, high_priority: 0},
        can_create_followup: true, can_create_commitment: true, can_whatsapp: true};
    window.posts = [];
    const history = customers.map(() => [{followup_datetime: "2026-12-14", outcome: "Call Again Later",
        contact_method: "Phone Call", remarks: "Call after lunch."}]);
    const promises = customers.map(() => []);
    window.frappe = {
        datetime: {str_to_user: v => v, add_days: (v,d) => new Date(Date.parse(v)+86400000*d).toISOString().slice(0,10)},
        msgprint: text => $("#notice").text(text), show_alert: o => $("#notice").text(o.message),
        set_route: () => $("#notice").text("Navigation is disabled in this demo."),
        call(req) {
            const a = req.args;
            const index = customers.findIndex(c => c.name === a.recovery_account);
            let message;
            if (req.method.endsWith(".get_dashboard")) message = dashboard;
            else if (req.method.endsWith(".get_account_summary")) {
                message = {numbers: [], history: history[index].slice(0,5), promises: promises[index]};
                if (window.delaySummary) { window.delayed = () => req.callback({message}); return; }
            } else if (req.method.endsWith(".record_followup")) {
                window.posts.push(a);
                if (window.failSave) { req.error(); req.always(); return; }
                history[index].unshift({...a, followup_datetime: dashboard.date});
                if (a.promised_date) promises[index].push({...a, remaining_amount: a.promised_amount,
                    commitment_status: "Upcoming"});
                customers[index].next_followup_date = a.next_followup_date;
                customers[index].followup_status = a.next_followup_date === dashboard.date ? "Due Today" : "Upcoming";
                message = {followup: "demo"};
            } else { $("#notice").text("Messaging is disabled in this demo."); return; }
            req.callback({message});
            req.always();
        }
    };
    const ui = window.payment_recovery_ui;
    ui.liveSearch = (input, fn) => input.on("input", fn);
    ui.recordSearch = () => {};
    const noop = () => {};
    window.controller = ui.mountRecovery({company: dashboard.company,
        page: {main: $("#main"), clear_primary_action: noop, set_secondary_action: noop, add_menu_item: noop}});
    window.controller.reload();
}
module.exports = fixture;

async function test() {
    const browser = await chromium.launch({executablePath: process.env.PR_QA_CHROME});
    try {
        const page = await browser.newPage();
        page.setDefaultTimeout(3000);
        const errors = [];
        page.on("pageerror", error => errors.push(error.message));
        await page.setContent('<div id="notice"></div><div id="main"></div>');
        await page.addStyleTag({path: path.resolve(__dirname, "../public/css/recovery_design.css")});
        for (const file of [require.resolve("jquery"), "../public/js/simple_recovery.js", "../public/js/workspace_panels.js"]) {
            await page.addScriptTag({path: path.resolve(__dirname, file)});
        }
        await page.evaluate(fixture);
        const click = name => page.getByRole("button", {name, exact: true}).click();
        const account = i => page.locator(".prs-account").nth(i).click();
        const notes = page.locator("textarea");
        await click("Promise to Pay");
        await click("Save");
        assert.equal(await page.evaluate(() => posts.length), 0);
        await click("Full balance");
        await click("+7 days");
        await notes.fill("Friday");
        await page.evaluate(() => {window.delaySummary = true;});
        await account(1);
        assert.equal(await notes.inputValue(), "");
        await page.evaluate(() => {window.delaySummary = false;});
        await account(0);
        await page.evaluate(() => window.delayed());
        assert.equal(await page.locator(".prs-history strong").count(), 1);
        assert.equal(await notes.inputValue(), "Friday");
        await click("Save & next");
        const first = await page.evaluate(() => posts[0]);
        assert.equal(first.company, "Demo Company");
        assert.equal(first.recovery_account, "A0");
        assert.equal(first.promised_date, "2026-12-24");
        assert.equal(first.next_followup_date, first.promised_date);
        assert.equal(first.promised_amount, "45000");
        assert.equal(await page.locator("h4").textContent(), "Blue Market");
        await click("No Response");
        await page.evaluate(() => {window.failSave = true;});
        await click("Save");
        await page.evaluate(() => {window.failSave = false;});
        await click("Save");
        assert.equal(await page.evaluate(() => posts[2].remarks), "No Response");
        await click("Payment Received");
        assert.match(await page.locator(".prs-detail").innerText(), /does not post/);
        await click("Full Dashboard");
        assert.ok(await page.locator(".pr-table").isVisible());
        await click("Simple Recovery");
        await page.locator(".prs-account").filter({hasText: "Amber Stores"}).click();
        assert.ok(await page.getByRole("button", {name: "Promise to Pay"}).isDisabled());
        await page.setViewportSize({width: 375, height: 812});
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await page.evaluate(() => {dashboard.can_create_followup = false; controller.reload();});
        assert.equal(await notes.count(), 0);
        assert.deepEqual(errors, []);
        console.log("Simple Recovery browser checks passed");
    } finally { await browser.close(); }
}
if (require.main === module) test().catch(err => {console.error(err); process.exitCode = 1;});
