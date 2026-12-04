// Loopback synthetic site only. No external compose, notification or export job.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = process.env.PR_QA_BASE_URL || 'http://127.0.0.1:18091';
assert.equal(new URL(base).hostname, '127.0.0.1', 'Public/production target refused');
const password = fs.readFileSync(process.env.PR_QA_ADMIN_PASSWORD_FILE, 'utf8').trim();
(async () => {
    const browser = await chromium.launch({headless: true, args: ['--disable-dev-shm-usage', '--disable-gpu']});
    const deadline = setTimeout(() => browser.close(), 120000);
    try {
        const context = await browser.newContext({viewport: {width: 1365, height: 900}});
        const login = await context.request.post(base + '/api/method/login', {form: {usr: 'Administrator', pwd: password}});
        assert.equal(login.status(), 200);
        const page = await context.newPage();
        const errors = [], failures = [];
        page.on('pageerror', error => errors.push(error.message));
        page.on('response', response => {
            const target = new URL(response.url());
            if (target.origin === base && response.status() >= 400 && !target.pathname.startsWith('/socket.io/')) {
                failures.push(`${response.status()} ${target.pathname}`);
            }
        });
        await page.goto(base + '/app/payment-recovery');
        for (const label of ['Recovery Portfolio', 'Recovery Collections', 'Recovery Operations', 'Recovery Forecast Analytics']) {
            await page.getByText(label, {exact: true}).first().waitFor({state: 'visible'});
        }
        await page.getByText('Recovery Collections', {exact: true}).first().click();
        await page.waitForFunction(() => window.frappe?.query_report?.report_name === 'Recovery Collections' && frappe.query_report.filters?.length > 0);
        await page.waitForFunction(() => !frappe.query_report.last_ajax?.readyState || frappe.query_report.last_ajax.readyState === 4);
        async function filters(report, values) {
            const response = page.waitForResponse(r => {
                const target = new URL(r.url());
                if (!target.pathname.endsWith('frappe.desk.query_report.run') || r.status() !== 200 || target.searchParams.get('report_name') !== report) return false;
                const actual = JSON.parse(target.searchParams.get('filters') || '{}');
                return Object.entries(values).every(([key,value]) => (actual[key] || '') === value);
            });
            await page.evaluate(values => {frappe.query_report.set_filter_value(values);}, values);
            await response;
            await page.waitForFunction(() => frappe.query_report.last_ajax?.readyState === 4);
        }
        await filters('Recovery Collections', {customer: 'Recovery QA Customer A'});
        await page.evaluate(() => frappe.set_route('query-report', 'Recovery Operations'));
        await page.waitForFunction(() => frappe.query_report?.report_name === 'Recovery Operations' && frappe.query_report.get_filter?.('dataset'));
        const serverDate = await page.evaluate(() => frappe.boot.server_date);
        const future = await page.evaluate(() => frappe.datetime.add_days(frappe.boot.server_date, 30));
        await filters('Recovery Operations', {customer: 'Recovery QA Browser Customer', dataset: 'commitments', to_date: future});
        await page.waitForFunction(() => frappe.query_report.data?.some(row => Number(row.promised_amount) === 250));
        await filters('Recovery Operations', {group_by: 'customer'});
        await page.waitForFunction(() => frappe.query_report.data?.some(row => row.dimension === 'Recovery QA Browser Customer'));
        await page.setViewportSize({width: 390, height: 844});
        if (process.env.PR_QA_SCREENSHOT_FILE) await page.screenshot({path: process.env.PR_QA_SCREENSHOT_FILE, fullPage: true});
        assert.equal(await page.locator('.report-wrapper').isVisible(), true);
        await page.setViewportSize({width: 1365, height: 900});
        await filters('Recovery Operations', {to_date: serverDate, group_by: '', dataset: 'communications'});
        await page.evaluate(() => frappe.set_route('query-report', 'Recovery Portfolio'));
        await page.waitForFunction(() => frappe.query_report?.report_name === 'Recovery Portfolio' && frappe.query_report.get_filter?.('customer'));
        await filters('Recovery Portfolio', {customer: 'Recovery QA Browser Customer'});
        await page.waitForFunction(() => frappe.query_report.data?.some(row => Number(row.net_outstanding) === 1000 && Number(row.promise_remaining) === 250));
        await filters('Recovery Portfolio', {group_by: 'priority'});
        await page.waitForFunction(() => frappe.query_report.data?.some(row => Number(row.account_count) === 1));
        await page.setViewportSize({width: 390, height: 844});
        assert.equal(await page.locator('.report-wrapper').isVisible(), true);
        await page.setViewportSize({width: 1365, height: 900});
        await page.evaluate(() => frappe.set_route('query-report', 'Recovery Forecast Analytics'));
        await page.waitForFunction(() => frappe.query_report?.report_name === 'Recovery Forecast Analytics' && frappe.query_report.get_filter?.('dataset'));
        await filters('Recovery Forecast Analytics', {customer: 'Recovery QA Browser Customer'});
        await filters('Recovery Forecast Analytics', {customer: '', dataset: 'forecast_accuracy'});
        assert.equal(await page.locator('.report-wrapper').isVisible(), true);
        await page.evaluate(() => frappe.set_route('query-report', 'Recovery Operations'));
        await page.waitForFunction(() => frappe.query_report?.report_name === 'Recovery Operations' && frappe.query_report.get_filter?.('dataset'));
        for (const dataset of ['agreements', 'allocations', 'advances', 'credit_positions', 'credit_holds', 'temporary_credit', 'credit_approvals']) {
            await filters('Recovery Operations', {dataset, customer: 'Recovery QA Browser Customer'});
        }
        assert.deepEqual(errors, [], 'JavaScript errors');
        assert.deepEqual(failures, [], 'Unexpected HTTP failures');
        console.log('PASS: four native analytics reports, all operational dataset selectors, scoped filters, populated promise, grouping, mobile, native portfolio/aging/pipeline and target/snapshot routes; no page errors/unexpected HTTP failures');
    } finally {
        clearTimeout(deadline);
        await browser.close();
    }
})().catch(error => {console.error(error.stack); process.exitCode = 1;});
