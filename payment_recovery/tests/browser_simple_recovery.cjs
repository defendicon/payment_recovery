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
                message = {numbers: [], invoices:true, payments:true, ledger:true, history: history[index].slice(0,5), promises: promises[index]};
                message.orders = index === 0 ? {current:45000, pending:7500, expected:52500,
                    items:[{name:"SO-1",date:dashboard.date,billed:25,remaining:7500}]} : null;
                if (window.delaySummary) { window.delayed = () => req.callback({message}); return; }
            } else if (req.method.endsWith(".transactions")) {
                message = {has_next:a.page < 3, records:[{posting_date:dashboard.date,
                    voucher_no:a.kind + "-" + a.customer + "-" + a.page, amount:8000}]};
            } else if (req.method.endsWith(".get_full_statement")) {
                window.lastLedger = a;
                const opening = a.from_date ? 500 : 0;
                message = {customer:a.customer,company:a.company,currency:"PKR",payment_view:a.payment_view,
                    from_date:a.from_date || "2024-01-01",to_date:a.to_date,statement_fingerprint:"a".repeat(64),
                    records:Array.from({length:205}, (_, i) => ({posting_date:dashboard.date, voucher_no:"GL-"+(i+1),
                        voucher_type:"Sales Invoice",account:"Receivables",debit:i===0?20:i===1?0:10,credit:i===0?0:i===1?4:2,
                        balance:opening+(i===0?20:(i+1)*8)})),
                    summary:{opening_balance:opening, total_debit:2050,total_credit:410,closing_balance:opening+1640}};
            } else if (req.method.endsWith(".get_summary")) {
                message = {currency:"PKR", can_pay:true, can_promise:true,
                    activity:[{officer:"Officer 1", followups:3, promises:1}],
                    rows:customers.map((c,i) => ({...c, name:c.customer_name, officer:"Officer " + (i+1),
                        outstanding:c.outstanding_balance, promised:1000, received:500, missed:i===0}))};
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
        const home = "https://desk.invalid/desk/payment-recovery";
        const center = home + "/payment-recovery-center";
        const selector = path.resolve(__dirname, "../public/js/customer_selector.js");
        await page.route("https://desk.invalid/**", route =>
            route.fulfill({contentType:"text/html", body:'<div id="notice"></div><div id="main"></div>'}));
        await page.goto(home + "?company=Demo");
        await page.addScriptTag({path:selector});
        await page.waitForURL(center + "?company=Demo");
        await page.evaluate(() => {
            window.frappe = {
                router: {on(event, fn) { if (event === "change") window.onRoute = fn; }},
                set_route(url) {
                    if (!frappe.route_flags.replace_route) throw Error("Blank history entry");
                    history.replaceState(null, "", url);
                    window.onRoute();
                }
            };
        });
        await page.addScriptTag({path:selector});
        for (const suffix of ["/recovery-summary", "/recovery-configuration", "/", "", "/other"]) {
            await page.evaluate(url => { history.pushState(null, "", url); window.onRoute(); }, home + suffix);
            await page.waitForURL(suffix === "/" || !suffix ? center : home + suffix);
        }
        await page.addStyleTag({content:".form-control{width:100%} .pr-toolbar,.pr-links{display:block!important}"});
        await page.addStyleTag({path: path.resolve(__dirname, "../public/css/recovery_design.css")});
        for (const file of [require.resolve("jquery"), "../public/js/simple_recovery.js", "../public/js/workspace_panels.js"]) {
            await page.addScriptTag({path: path.resolve(__dirname, file)});
        }
        await page.evaluate(fixture);
        assert.ok(await page.evaluate(() => {
            const filters = [...document.querySelectorAll(".pr-toolbar select")];
            return filters.length === 2 && filters[0].offsetTop === filters[1].offsetTop &&
                filters[0].offsetWidth <= 190 && filters[0].offsetLeft < filters[1].offsetLeft;
        }));
        const click = name => page.getByRole("button", {name, exact: true}).click();
        const account = i => page.locator(".prs-account").nth(i).click();
        const notes = page.locator("textarea");
        const projection = page.locator(".prs-projection");
        assert.match(await projection.innerText(), /52,500/);
        await projection.locator("summary").click();
        assert.match(await projection.innerText(), /25% billed/);
        assert.match(await projection.innerText(), /7,500/);
        for (const tab of ["Invoices", "Payments"]) {
            await click(tab);
            const nav = page.locator(".prs-pages button");
            for (const number of [1,2,3]) {
                assert.deepEqual(await nav.allTextContents(), ["Next","Previous","Close"]);
                assert.equal(await nav.nth(0).isDisabled(), number === 3);
                assert.equal(await nav.nth(1).isDisabled(), number === 1);
                assert.ok((await page.locator(".pr-ledger").innerText()).includes(tab.toLowerCase()+"-C0-"+number));
                if (number === 3) break;
                await click("Next");
            }
            await click("Previous");
            await click("Previous");
            assert.ok(await nav.nth(1).isDisabled());
            await click("Close");
            assert.equal(await page.locator(".pr-ledger").count(), 0);
        }
        await click("Ledger");
        await page.getByText("GL-205", {exact:true}).waitFor();
        assert.equal(await page.locator(".pr-ledger tbody tr").count(), 205);
        assert.deepEqual(await page.locator(".pr-ledger tfoot td").allTextContents(),
            ["PKR 2,050", "PKR 410", "PKR 1,640"]);
        const ledgerRows = page.locator(".pr-ledger tbody tr");
        assert.equal(await ledgerRows.nth(0).locator(".prs-side").innerText(), "Dr");
        assert.equal(await ledgerRows.nth(1).locator(".prs-side").innerText(), "Cr");
        assert.equal(await ledgerRows.nth(0).locator("td.prs-debit").innerText(), "PKR 20");
        assert.equal(await ledgerRows.nth(1).locator("td.prs-credit").innerText(), "PKR 4");
        assert.equal(await ledgerRows.nth(2).locator(".prs-side").count(), 2);
        assert.equal(await page.evaluate(() => window.lastLedger.from_date), undefined);
        assert.equal(await page.evaluate(() => window.lastLedger.payment_view), "consolidated");
        const mode = page.getByRole("combobox", {name:"Payments"});
        await mode.selectOption("detailed");
        assert.equal(await page.evaluate(() => window.lastLedger.payment_view), "detailed");
        const exports = [];
        await page.route("**/api/method/payment_recovery.customer360.ledger_export.export_statement?*", route => {
            const args = Object.fromEntries(new URL(route.request().url()).searchParams);
            exports.push(args);
            return route.fulfill({contentType:"application/octet-stream",
                body:args.export_format === "xlsx" ? "PKfixture" : "%PDF-fixture"});
        });
        for (const [label, ext] of [["Download PDF","pdf"],["Download Excel","xlsx"]]) {
            const [file] = await Promise.all([page.waitForEvent("download"), click(label)]);
            assert.equal(file.suggestedFilename(), "Ledger_C0_2024-01-01_2026-12-17." + ext);
            assert.equal(exports.at(-1).company, "Demo Company");
            assert.equal(exports.at(-1).payment_view, "detailed");
            assert.equal(exports.at(-1).expected_fingerprint, "a".repeat(64));
        }
        await click("Preview PDF");
        await page.locator("iframe").waitFor();
        await click("Close preview");
        await page.getByLabel("From date").fill("2026-01-01");
        await click("Apply");
        assert.equal(await page.evaluate(() => window.lastLedger.from_date), "2026-01-01");
        assert.deepEqual(await page.locator(".pr-ledger tfoot td").allTextContents(),
            ["PKR 2,050", "PKR 410", "PKR 2,140"]);
        await click("All dates");
        assert.equal(await mode.inputValue(), "detailed");
        await mode.selectOption("consolidated");
        assert.equal(await page.evaluate(() => window.lastLedger.payment_view), "consolidated");
        assert.equal(await page.getByLabel("From date").inputValue(), "2024-01-01");
        await click("Close");
        await click("Promise to Pay");
        await click("Save");
        assert.equal(await page.evaluate(() => posts.length), 0);
        await click("Full balance");
        await click("+7 days");
        await notes.fill("Friday");
        await page.evaluate(() => {window.delaySummary = true;});
        await account(1);
        assert.equal(await notes.inputValue(), "");
        await notes.fill("discard this");
        await click("Cancel");
        assert.equal(await notes.inputValue(), "");
        await click("Promise to Pay");
        await click("Full balance");
        await click("Today");
        await page.getByLabel("Contact method").selectOption("Visit");
        await click("Cancel");
        assert.equal(await page.getByLabel("Contact method").inputValue(), "Phone Call");
        assert.equal(await page.locator(".prs-field input[type=date]").inputValue(), "2026-12-18");
        assert.equal(await page.locator(".prs-field input[type=number]").inputValue(), "");
        assert.ok(await page.getByRole("button", {name:"Save",exact:true}).isDisabled());
        assert.equal(await page.evaluate(() => posts.length), 0);
        await page.evaluate(() => {window.delaySummary = false;});
        await account(0);
        await page.evaluate(() => window.delayed());
        assert.equal(await page.locator(".prs-history strong").count(), 1);
        assert.equal(await notes.inputValue(), "Friday");
        assert.match(await projection.innerText(), /52,500/);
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
        assert.equal(await page.getByText("Full Dashboard").count(), 0);
        await page.locator(".prs-account").filter({hasText: "Amber Stores"}).click();
        assert.ok(await page.getByRole("button", {name: "Promise to Pay"}).isDisabled());
        await page.setViewportSize({width: 375, height: 812});
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await page.evaluate(() => {dashboard.can_create_followup = false; controller.reload();});
        assert.equal(await notes.count(), 0);
        await page.evaluate(() => {
            frappe.pages = {"recovery-summary":{}};
            frappe.datetime.get_today = () => dashboard.date;
            frappe.ui = {make_app_page: () => ({main: $("#main").empty()})};
            window.payment_recovery_ui.mountCompanyPage = ({page, mount}) =>
                mount({page,company:dashboard.company,isCurrent:()=>true});
        });
        await page.addScriptTag({path:path.resolve(__dirname,
            "../payment_recovery/page/recovery_summary/recovery_summary.js")});
        await page.evaluate(() => {
            const summary = frappe.pages["recovery-summary"];
            const wrapper = {};
            summary.on_page_load(wrapper);
            summary.on_page_show(wrapper);
        });
        assert.match(await page.locator(".pr-summary").innerText(), /99,000/);
        await page.locator("select").selectOption("Officer 1");
        assert.equal(await page.locator("tbody tr").count(), 1);
        assert.match(await page.locator("#main").innerText(), /3 follow-ups/);
        assert.match(await page.locator(".pr-summary").innerText(), /45,000/);
        assert.deepEqual(errors, []);
        console.log("Simple Recovery browser checks passed");
    } finally { await browser.close(); }
}
if (require.main === module) test().catch(err => {console.error(err); process.exitCode = 1;});
