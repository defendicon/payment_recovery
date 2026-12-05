// Additional-only named user's initial selection must never request the default.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = 'http://127.0.0.1:18091';
assert.ok(process.env.PR_QA_NAMED_USER && process.env.PR_QA_NAMED_PASSWORD, 'Ephemeral named QA login required');
(async () => {
    const browser = await chromium.launch({headless: true, args: ['--disable-dev-shm-usage', '--disable-gpu']});
    const deadline = setTimeout(() => browser.close(), 90000);
    try {
        const context = await browser.newContext({viewport: {width: 390, height: 844}});
        const login = await context.request.post(base + '/api/method/login', {form: {
            usr: process.env.PR_QA_NAMED_USER, pwd: process.env.PR_QA_NAMED_PASSWORD}});
        assert.equal(login.status(), 200);
        const page = await context.newPage();
        const errors = [], failures = [], companies = [];
        page.on('pageerror', error => errors.push(error.message));
        page.on('response', response => {
            const url = new URL(response.url());
            if (url.origin === base && response.status() >= 400 && !url.pathname.startsWith('/socket.io/')) {
                failures.push(`${response.status()} ${url.pathname}`);
            }
        });
        page.on('request', request => {
            if (/\/api\/method\/payment_recovery\.(forecasting|customer360|dashboard|credit|commitments|assignment|communication)\./.test(request.url())) {
                const args = request.method() === 'GET' ? new URL(request.url()).searchParams : new URLSearchParams(request.postData());
                companies.push(args.get('company'));
            }
        });
        await page.goto(base + '/app/recovery-forecast-center');
        await page.locator('.pr-fc-metrics').first().waitFor({timeout: 45000}).catch(async error => {
            console.error(JSON.stringify({url: page.url(), errors, failures, companies,
                view: await page.locator('body').innerText().then(text => text.slice(0, 1400))}));
            throw error;
        });
        const picker = page.getByLabel('Recovery company', {exact: true});
        assert.equal(await picker.inputValue(), 'Recovery Configuration HTTP QA');
        assert.deepEqual(await picker.locator('option').evaluateAll(options => options.map(option => option.value)),
            ['', 'Recovery Configuration HTTP QA']);
        assert.ok(companies.length >= 2 && companies.every(company => company === 'Recovery Configuration HTTP QA'));
        if (await page.locator('.modal:visible').count()) {
            console.error('Unexpected Desk modal:', await page.locator('.modal:visible').first().innerText());
            throw new Error('Unexpected modal before company settings navigation');
        }
        await page.getByRole('button', {name: 'Settings', exact: true}).click();
        await page.waitForFunction(() => window.cur_frm?.doc?.doctype === 'Recovery Company Settings'
            && cur_frm.doc.company === 'Recovery Configuration HTTP QA');
        await page.evaluate(async () => {await frappe.set_route('recovery-configuration');});
        await page.waitForFunction(() => frappe.get_route()[0] === 'Form'
            && frappe.get_route()[1] === 'Recovery Company Settings'
            && frappe.get_route()[2] === 'Recovery Configuration HTTP QA');
        let release;
        let holding = false;
        const held = new Promise(resolve => {
            page.route('**/api/method/payment_recovery.configuration.api.get_companies*', async route => {
                if (holding) return route.continue();
                holding = true;
                const response = await route.fetch();
                await new Promise(done => {release = done; resolve();});
                await route.fulfill({response});
            });
        });
        // Do not await Frappe's global AJAX-idle route promise while deliberately
        // holding that route's metadata response.
        await page.evaluate(() => {frappe.set_route('recovery-configuration');});
        await held;
        await page.evaluate(() => {frappe.set_route('recovery-forecast-center');});
        await page.locator('.pr-fc-metrics').first().waitFor();
        release();
        await page.waitForTimeout(300);
        assert.equal(await page.evaluate(() => frappe.get_route()[0]), 'recovery-forecast-center',
            'Hidden configuration page must not redirect after its metadata arrives');
        for (const route of ['customer-360', 'payment-recovery-center', 'credit-management-center',
            'advanced-recovery-center', 'recovery-assignment-manager', 'recovery-communication-center']) {
            await page.evaluate(route => {frappe.set_route(route);}, route);
            const companyPicker = page.locator('#page-' + route).getByLabel('Recovery company', {exact: true});
            await page.waitForFunction(route => document.querySelector(`#page-${route} [aria-label="Recovery company"]`)?.value === 'Recovery Configuration HTTP QA', route);
            assert.deepEqual(await companyPicker.locator('option').evaluateAll(options => options.map(option => option.value)),
                ['', 'Recovery Configuration HTTP QA']);
        }
        assert.ok(companies.length > 5 && companies.every(company => company === 'Recovery Configuration HTTP QA'),
            'Additional-only centers must never request default-company data');
        assert.deepEqual(errors, []);
        assert.deepEqual(failures, []);
        console.log('PASS named additional-only mobile Forecast/Customer360/Recovery/Credit/Advanced/Assignment/Communication company metadata and explicit requests, settings/configuration redirect/stale navigation; unauthorized default never requested');
    } finally {
        clearTimeout(deadline);
        await browser.close();
    }
})().catch(error => {console.error(error); process.exitCode = 1;});
