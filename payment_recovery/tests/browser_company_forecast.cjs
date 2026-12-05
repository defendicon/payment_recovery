// Real company selection, currencies and stale responses, private loopback only.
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
        const errors = [], failures = [], observed = [];
        page.on('pageerror', error => errors.push(error.stack || error.message));
        page.on('response', response => {
            const url = new URL(response.url());
            if (url.origin === base && response.status() >= 400 && !url.pathname.startsWith('/socket.io/')) {
                failures.push(`${response.status()} ${url.pathname}`);
            }
        });
        page.on('request', request => {
            if (request.url().includes('/api/method/payment_recovery.forecasting.')) {
                const params = request.method() === 'GET' ? new URL(request.url()).searchParams : new URLSearchParams(request.postData());
                observed.push(params.get('company'));
            }
        });
        await page.goto(base + '/app/recovery-forecast-center');
        const picker = page.getByLabel('Recovery company', {exact: true});
        await page.locator('.pr-fc-metrics').first().waitFor({timeout: 60000});
        // Resize while the native chart's initial data update would be animating.
        // Keep the real chart/observer and strict page-error assertion below.
        for (let resize = 0; resize < 3; resize++) {
            await page.setViewportSize({width: 390, height: 844});
            await page.waitForTimeout(100);
            await page.setViewportSize({width: 1365, height: 900});
            await page.waitForTimeout(100);
        }
        assert.equal(await picker.inputValue(), 'Recovery Integration QA');
        await page.getByRole('button', {name: 'Settings', exact: true}).click();
        await page.waitForFunction(() => window.cur_frm?.doc?.doctype === 'Payment Recovery Settings');
        assert.ok(!page.url().endsWith('/undefined'));
        await page.evaluate(() => {frappe.set_route('recovery-forecast-center');});
        await page.locator('.pr-fc-metrics').first().waitFor();
        let holding = false;
        const held = new Promise(resolve => {
            page.route('**/api/method/payment_recovery.forecasting.api.get_forecast?**', async route => {
                const company = new URL(route.request().url()).searchParams.get('company');
                if (company !== 'Recovery Integration QA' || holding) return route.continue();
                holding = true;
                const response = await route.fetch();
                await new Promise(done => { release = done; resolve(); });
                await route.fulfill({response});
            });
        });
        await page.locator('.pr-fc-horizon').selectOption('7');
        await held;
        const fresh = page.waitForResponse(response => response.url().includes('api.get_forecast?')
            && new URL(response.url()).searchParams.get('company') === 'Recovery Scheduler USD QA');
        await picker.selectOption('Recovery Scheduler USD QA');
        assert.equal((await (await fresh).json()).message.currency, 'USD');
        await page.waitForFunction(() => document.querySelector('.pr-fc-metrics')?.textContent.includes('$'));
        release();
        await page.waitForTimeout(300);
        assert.equal(await picker.inputValue(), 'Recovery Scheduler USD QA');
        assert.ok(!(await page.locator('.pr-fc-content').innerText()).includes('₨'));
        await page.getByRole('button', {name: 'Settings', exact: true}).click();
        await page.waitForFunction(() => window.cur_frm?.doc?.doctype === 'Recovery Company Settings'
            && cur_frm.doc.company === 'Recovery Scheduler USD QA');
        await page.evaluate(() => frappe.set_route('recovery-forecast-center'));
        await page.locator('.pr-fc-metrics').first().waitFor();
        assert.equal(await picker.inputValue(), 'Recovery Scheduler USD QA');
        await page.setViewportSize({width: 390, height: 844});
        assert.equal(await picker.isVisible(), true);
        assert.ok((await picker.boundingBox()).width <= 390);
        assert.ok(observed.length > 3 && observed.every(Boolean), 'Every financial request must carry a company');
        await page.setViewportSize({width: 1365, height: 900});
        await page.evaluate(() => {
            frappe.route_options = {companies: ['Recovery Integration QA', 'Recovery Scheduler USD QA'], dataset: 'collections'};
            frappe.set_route('query-report', 'Recovery Consolidated Analytics');
        });
        await page.waitForFunction(() => frappe.query_report?.report_name === 'Recovery Consolidated Analytics'
            && frappe.query_report.data?.length === 2 && frappe.query_report.last_ajax?.readyState === 4);
        const report = await page.evaluate(() => ({currencies: frappe.query_report.data.map(row => row.currency),
            total: frappe.query_report.report_doc.add_total_row,
            selected: frappe.query_report.get_filter_value('companies')}));
        assert.deepEqual(report.currencies.sort(), ['PKR', 'USD']);
        assert.ok(!report.total);
        assert.equal(report.selected.length, 2);
        const metadata = await page.evaluate(async () => frappe.query_report.get_filter('companies').df.get_data('Scheduler'));
        assert.ok(metadata.some(row => row.value === 'Recovery Scheduler USD QA' && row.description === 'USD'));
        await page.setViewportSize({width: 390, height: 844});
        assert.equal(await page.locator('.report-wrapper').isVisible(), true);
        assert.deepEqual(errors, []);
        assert.deepEqual(failures, []);
        console.log('PASS Forecast Center company selection, explicit requests, delayed PKR response cannot replace USD, own settings route, cached return/mobile; native consolidated companies/PKR+USD/no grand total/metadata/mobile; no saves');
    } finally {
        if (release) release();
        clearTimeout(deadline);
        await browser.close();
    }
})().catch(error => { console.error(error); process.exitCode = 1; });
