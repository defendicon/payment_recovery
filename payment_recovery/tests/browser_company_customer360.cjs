// Same customer, two companies and embedded views; private loopback only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = 'http://127.0.0.1:18091';
const password = fs.readFileSync(process.env.PR_QA_ADMIN_PASSWORD_FILE, 'utf8').trim();
(async () => {
    const browser = await chromium.launch({headless: true, args: ['--disable-dev-shm-usage', '--disable-gpu']});
    const deadline = setTimeout(() => browser.close(), 90000);
    let release;
    try {
        const context = await browser.newContext({viewport: {width: 1365, height: 900}});
        const login = await context.request.post(base + '/api/method/login', {form: {usr: 'Administrator', pwd: password}});
        assert.equal(login.status(), 200);
        const page = await context.newPage();
        const errors = [], failures = [], requests = [];
        page.on('pageerror', error => errors.push(error.stack || error.message));
        page.on('response', response => {
            const url = new URL(response.url());
            if (url.origin === base && response.status() >= 400 && !url.pathname.startsWith('/socket.io/'))
                failures.push(`${response.status()} ${url.pathname}`);
        });
        page.on('request', request => {
            if (/\/api\/method\/payment_recovery\.(customer360|credit|commitments|dashboard|forecasting)\./.test(request.url())) {
                const args = request.method() === 'GET' ? new URL(request.url()).searchParams : new URLSearchParams(request.postData());
                requests.push({method: request.url().split('?')[0], company: args.get('company')});
            }
        });
        await page.goto(base + '/app/customer-360');
        const picker = page.locator('#page-customer-360').getByLabel('Recovery company', {exact: true});
        await page.waitForFunction(() => document.querySelector('[aria-label="Recovery company"]')?.value === 'Recovery Integration QA');
        async function selectCustomer() {
            await page.evaluate(() => {
                frappe.route_options = {customer: 'Recovery QA Customer A'};
                frappe.container.page.pr360_reload();
            });
            await page.getByRole('button', {name: 'Recovery', exact: true}).waitFor();
        }
        await selectCustomer();
        // Model a user whose local calendar has crossed midnight before the
        // backend. Report defaults and max dates must still match server_date.
        await page.evaluate(() => {
            frappe.datetime.get_today = () => frappe.datetime.add_days(frappe.boot.server_date, 1);
        });
        let holding = false;
        const held = new Promise(resolve => {
            page.route('**/api/method/payment_recovery.customer360.api.get_overview?**', async route => {
                const args = new URL(route.request().url()).searchParams;
                if (args.get('company') !== 'Recovery Integration QA' || holding) return route.continue();
                holding = true;
                const response = await route.fetch();
                await new Promise(done => {release = done; resolve();});
                await route.fulfill({response});
            });
        });
        await page.getByRole('button', {name: 'Refresh', exact: true}).first().click();
        await held;
        await picker.selectOption('Recovery Scheduler USD QA');
        assert.equal(await page.getByRole('button', {name: 'Recovery', exact: true}).count(), 0);
        await selectCustomer();
        release();
        await page.waitForTimeout(200);
        assert.equal(await picker.inputValue(), 'Recovery Scheduler USD QA');
        await page.getByRole('button', {name: 'Recovery', exact: true}).click();
        await page.locator('.pr-customer-forecast .pr-fc-metric').first().waitFor();
        assert.match(await page.locator('.pr-customer-forecast').innerText(), /\$/);
        await page.getByRole('button', {name: 'Commitments', exact: true}).click();
        await page.locator('.pr-advanced').getByText('Recovery Scheduler USD QA', {exact: true}).waitFor();
        await page.getByRole('button', {name: 'Credit', exact: true}).click();
        await page.locator('.pr-credit-profile-v2').waitFor();
        const ledgerResponse = page.waitForResponse(response =>
            response.url().includes('customer360.ledger_api.get_statement'));
        await page.getByRole('button', {name: 'Accounts', exact: true}).click();
        await page.getByText('Customer General Ledger', {exact: true}).waitFor();
        const ledger = await ledgerResponse;
        assert.equal(ledger.status(), 200);
        assert.equal(await page.getByLabel('To date', {exact: true}).inputValue(),
            await page.evaluate(() => frappe.boot.server_date));
        try {
            await page.getByRole('button', {name: 'Risk', exact: true}).click();
        } catch (error) {
            console.error('Customer360 blocking-dialog diagnostic:', JSON.stringify({
                dialogs: await page.locator('.modal:visible').allTextContents(), failures, errors
            }));
            throw error;
        }
        await page.getByText('Receivable Aging', {exact: true}).waitFor();
        assert.equal(await page.getByLabel('Report date', {exact: true}).inputValue(),
            await page.evaluate(() => frappe.boot.server_date));
        const before = requests.length;
        await page.evaluate(() => {frappe.set_route('recovery-forecast-center');});
        await page.locator('.pr-fc-metrics').first().waitFor();
        // Cached Customer360 must clear figures before a delayed metadata reply.
        let metadataRelease;
        const metadataHeld = new Promise(resolve => {
            page.route('**/api/method/payment_recovery.configuration.api.get_companies*', async route => {
                const response = await route.fetch();
                await new Promise(done => {metadataRelease = done; resolve();});
                await route.fulfill({response});
            });
        });
        await page.evaluate(() => {frappe.set_route('customer-360');});
        await metadataHeld;
        assert.equal(await page.getByRole('button', {name: 'Risk', exact: true}).count(), 0);
        metadataRelease();
        await page.unroute('**/api/method/payment_recovery.configuration.api.get_companies*');
        await page.getByRole('button', {name: 'Recovery', exact: true}).waitFor();
        assert.equal(await picker.inputValue(), 'Recovery Scheduler USD QA');
        await page.setViewportSize({width: 390, height: 844});
        assert.ok((await picker.boundingBox()).width <= 390);
        await page.setViewportSize({width: 1365, height: 900});
        for (const [route, marker, method] of [['advanced-recovery-center', '.pr-advanced', 'commitments.center.get_context'],
            ['credit-management-center', '.pr-credit-center', 'credit.api.get_dashboard'],
            ['payment-recovery-center', '.pr-dashboard', 'dashboard.get_dashboard'],
            ['recovery-assignment-manager', '.pr-assignment', 'assignment.get_assignment_data'],
            ['recovery-communication-center', 'p[role="status"]', 'communication.center.get_center']]) {
            const loaded = page.waitForResponse(response => {
                if (!response.url().includes(method)) return false;
                const request = response.request();
                const args = request.method() === 'GET' ? new URL(request.url()).searchParams : new URLSearchParams(request.postData());
                return args.get('company') === 'Recovery Scheduler USD QA';
            });
            await page.evaluate(route => {
                frappe.route_options = {company: 'Recovery Scheduler USD QA'};
                frappe.set_route(route);
            }, route);
            await page.waitForFunction(route => document.querySelector(`#page-${route} [aria-label="Recovery company"]:not([disabled])`)?.value === 'Recovery Scheduler USD QA', route);
            const activePage = page.locator('#page-' + route);
            await activePage.locator(marker).waitFor();
            const result = (await (await loaded).json()).message;
            if (result.company) assert.equal(result.company, 'Recovery Scheduler USD QA');
            else assert.equal(result.status, 'DISABLED');
            assert.equal(await activePage.getByLabel('Recovery company', {exact: true}).inputValue(), 'Recovery Scheduler USD QA');
            console.log('PASS selected company request:', route);
        }
        // Empty-registry metadata is separately verified on the genuinely fresh
        // database. Exercise its UI path without changing this site's Single.
        await page.route('**/api/method/payment_recovery.configuration.api.get_companies*', route =>
            route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify({message: {
                default_company: null, companies: [], can_initialize_default: true
            }})}));
        await page.evaluate(() => {frappe.set_route('recovery-configuration');});
        await page.getByRole('button', {name: 'Configure Default Recovery Company', exact: true}).click();
        await page.waitForFunction(() => window.cur_frm?.doc?.doctype === 'Payment Recovery Settings');
        await page.unroute('**/api/method/payment_recovery.configuration.api.get_companies*');
        assert.ok(requests.length > before);
        assert.ok(requests.length > 8 && requests.every(row => row.company), JSON.stringify(requests));
        assert.deepEqual(errors, []);
        assert.deepEqual(failures, []);
        console.log('PASS Customer360 same customer/two companies; stale profile/cached return; explicit ledger/aging/embedded recovery/forecast/advanced/credit; mobile; zero JS/HTTP errors');
    } finally {
        if (release) release();
        clearTimeout(deadline);
        await browser.close();
    }
})().catch(error => {console.error(error.stack); process.exitCode = 1;});
