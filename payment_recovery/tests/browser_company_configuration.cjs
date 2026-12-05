// Native configuration foundation only, private fictional loopback site.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = process.env.PR_QA_BASE_URL || 'http://127.0.0.1:18091';
assert.equal(new URL(base).origin, 'http://127.0.0.1:18091', 'Private loopback QA required');
const password = fs.readFileSync(process.env.PR_QA_ADMIN_PASSWORD_FILE, 'utf8').trim();
(async () => {
    const browser = await chromium.launch({headless: true, args: ['--disable-dev-shm-usage', '--disable-gpu']});
    const deadline = setTimeout(() => browser.close(), 90000);
    try {
        const context = await browser.newContext({viewport: {width: 1365, height: 900}});
        const login = await context.request.post(base + '/api/method/login', {
            form: {usr: 'Administrator', pwd: password}
        });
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
        await page.goto(base + '/app/recovery-company-settings/Recovery%20Configuration%20HTTP%20QA');
        await page.waitForFunction(() => window.cur_frm?.doc?.doctype === 'Recovery Company Settings'
            && cur_frm.doc.company === 'Recovery Configuration HTTP QA' && cur_frm.fields_dict.company_currency);
        await page.waitForFunction(() => cur_frm.fields_dict.company.df.read_only);
        const saved = await page.evaluate(() => ({currency: cur_frm.doc.company_currency,
            enabled: cur_frm.doc.enabled,
            flags: Object.keys(cur_frm.doc).filter(key => key.startsWith('enable_')).map(key => cur_frm.doc[key]),
            accountFilter: cur_frm.fields_dict.receivable_account.get_query().filters}));
        assert.equal(saved.currency, 'USD');
        assert.equal(saved.enabled, 0);
        assert.ok(saved.flags.every(value => !value));
        assert.deepEqual(saved.accountFilter, {company: 'Recovery Configuration HTTP QA', account_type: 'Receivable', is_group: 0});
        await page.setViewportSize({width: 390, height: 844});
        assert.equal(await page.locator('.form-layout').isVisible(), true);
        await page.evaluate(() => frappe.new_doc('Recovery Company Settings'));
        await page.waitForFunction(() => window.cur_frm?.doc?.__islocal && cur_frm.doc.doctype === 'Recovery Company Settings');
        await page.evaluate(async () => {
            await cur_frm.set_value('company', 'Recovery Integration QA');
            await cur_frm.set_value('company', 'Recovery Configuration HTTP QA');
        });
        await page.waitForFunction(() => cur_frm.doc.company_currency === 'USD');
        assert.equal(await page.evaluate(() => cur_frm.doc.receivable_account || null), null);
        assert.equal(await page.evaluate(() => cur_frm.doc.enabled), 0);
        assert.deepEqual(errors, []);
        assert.deepEqual(failures, []);
        console.log('PASS native additional-company form, immutable saved identity, account filter, company/currency switching, defaults and mobile; no saves');
    } finally {
        clearTimeout(deadline);
        await browser.close();
    }
})().catch(error => {console.error(error); process.exitCode = 1;});
