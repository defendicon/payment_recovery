// Populated native journal statement, real named login and actual blob download.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = 'http://127.0.0.1:18091';
(async () => {
    const browser = await chromium.launch({headless: true, args: ['--disable-dev-shm-usage', '--disable-gpu']});
    const deadline = setTimeout(() => browser.close(), 90000);
    try {
        const context = await browser.newContext({viewport: {width: 1365, height: 900}, acceptDownloads: true});
        const login = await context.request.post(base + '/api/method/login', {form: {
            usr: process.env.PR_QA_NAMED_USER, pwd: process.env.PR_QA_NAMED_PASSWORD
        }});
        assert.equal(login.status(), 200);
        const page = await context.newPage();
        const errors = [], failures = [];
        page.on('pageerror', error => errors.push(error.message));
        page.on('response', response => {
            const url = new URL(response.url());
            if (url.origin === base && response.status() >= 400 && !url.pathname.startsWith('/socket.io/'))
                failures.push(`${response.status()} ${url.pathname}`);
        });
        await page.goto(base + '/app/customer-360');
        await page.waitForFunction(() => document.querySelector('[aria-label="Recovery company"]:not([disabled])')?.value === 'Recovery Integration QA');
        await page.evaluate(() => {
            frappe.route_options = {customer: 'Recovery QA Browser Customer'};
            frappe.container.page.pr360_reload();
        });
        const loaded = page.waitForResponse(response => response.url().includes('ledger_api.get_statement'));
        await page.getByRole('button', {name: 'Accounts', exact: true}).click();
        const result = (await (await loaded).json()).message;
        assert.equal(result.status, 'SUCCESS');
        assert.equal(result.summary.closing_balance, 1000);
        assert.ok(result.records.some(row => row.voucher_type === 'Journal Entry'));
        await page.getByRole('button', {name: result.records[0].voucher_no, exact: true}).waitFor();
        await page.getByLabel('Voucher Type', {exact: true}).selectOption('Journal Entry');
        const filtered = page.waitForResponse(response => response.url().includes('ledger_api.get_statement'));
        await page.getByRole('button', {name: 'Apply Filters', exact: true}).click();
        assert.equal((await (await filtered).json()).message.records[0].voucher_type, 'Journal Entry');
        const downloaded = page.waitForEvent('download');
        await page.getByRole('button', {name: 'Export Excel', exact: true}).click();
        const download = await downloaded;
        assert.match(download.suggestedFilename(), /\.xlsx$/);
        const stream = await download.createReadStream();
        const chunks = [];
        for await (const chunk of stream) chunks.push(chunk);
        const bytes = Buffer.concat(chunks);
        assert.ok(bytes.length > 100);
        assert.equal(bytes.subarray(0, 2).toString(), 'PK');
        await page.setViewportSize({width: 390, height: 844});
        await page.getByRole('button', {name: 'Export Excel', exact: true}).waitFor();
        await page.getByRole('button', {name: result.records[0].voucher_no, exact: true}).waitFor();
        assert.deepEqual(errors, []);
        assert.deepEqual(failures, []);
        console.log('PASS named Customer360 populated journal/native statement/filter/XLSX blob/mobile; zero JS/HTTP errors');
    } finally {
        clearTimeout(deadline);
        await browser.close();
    }
})().catch(error => {console.error(error.stack); process.exitCode = 1;});
