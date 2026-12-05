// Real browser smoke test against an isolated loopback QA server only.
// PR_QA_PLAYWRIGHT points to a private Playwright installation, not app dependencies.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = process.env.PR_QA_BASE_URL || 'http://127.0.0.1:18091';
const url = new URL(base);
assert.equal(url.hostname, '127.0.0.1', 'Public/production browser target refused');
const password = fs.readFileSync(process.env.PR_QA_ADMIN_PASSWORD_FILE, 'utf8').trim();
(async () => {
    const browser = await chromium.launch({headless:true, args:['--disable-dev-shm-usage','--disable-gpu']});
    try {
        const context = await browser.newContext({viewport:{width:1365,height:900}});
        const login = await context.request.post(base+'/api/method/login', {form:{usr:'Administrator',pwd:password}});
        assert.equal(login.status(),200, 'Synthetic administrator login failed');
        const page = await context.newPage();
        const errors=[], networkErrors=[];
        page.on('pageerror',error=>errors.push(error.message));
        page.on('response',response=>{
            const target=new URL(response.url());
            // This loopback fixture intentionally runs no Socket.IO service.
            if (target.origin===url.origin && response.status()>=400 && !target.pathname.startsWith('/socket.io/')) {
                networkErrors.push(`${response.status()} ${target.pathname}`);
            }
        });
        await page.goto(base+'/app/recovery-forecast-center');
        await page.locator('.pr-fc-metrics').first().waitFor({timeout:60000});
        assert.match(await page.locator('.pr-fc-content').innerText(),/Combined Projection/);
        assert.match(await page.locator('.pr-fc-content').innerText(),/Financial Reconciliation/);
        await Promise.all([
            page.waitForResponse(r=>r.url().includes('api.get_forecast')&&r.status()===200),
            page.locator('.pr-fc-horizon').selectOption('7')
        ]);
        const forecast = await context.request.get(base+'/api/method/payment_recovery.forecasting.api.get_forecast?days=7');
        assert.ok((await forecast.json()).message.summary.committed >= 250,'Populated synthetic promise missing from company total');
        const fixtureForecast = await context.request.get(base + '/api/method/payment_recovery.forecasting.api.get_forecast?' +
            new URLSearchParams({days: '7', customer: 'Recovery QA Browser Customer'}));
        assert.equal(fixtureForecast.status(), 200);
        assert.equal((await fixtureForecast.json()).message.summary.committed, 250, 'Exact populated customer promise missing');
        let saved;
        for (let attempt=0; attempt<2; attempt++) {
            await page.getByRole('button',{name:'Save Forecast',exact:true}).click();
            const response = page.waitForResponse(r=>r.url().includes('save_forecast_snapshot')&&r.status()===200);
            await page.getByRole('button',{name:'Yes',exact:true}).click();
            saved = (await (await response).json()).message;
            assert.ok(['CREATED','ALREADY_EXISTS'].includes(saved.status));
            if (attempt===1) assert.equal(saved.status,'ALREADY_EXISTS');
            // Wait for Bootstrap's closing transition before the next action.
            await page.locator('.modal:visible').waitFor({state:'hidden',timeout:5000});
        }
        await page.getByRole('button',{name:'Recovery Plan',exact:true}).click();
        await page.locator('.pr-fc-plan-table').waitFor();
        await page.getByRole('button',{name:'Targets',exact:true}).click();
        await page.getByRole('button',{name:'Target Register',exact:true}).waitFor();
        await page.getByRole('button',{name:'Performance',exact:true}).click();
        await page.getByText('Officer Performance',{exact:true}).waitFor();
        await page.getByRole('button',{name:'History',exact:true}).click();
        await page.getByLabel('Forecast snapshot',{exact:true}).selectOption(saved.snapshot);
        const evaluation=page.waitForResponse(r=>r.url().includes('evaluate_snapshot')&&r.status()===200);
        await page.getByRole('button',{name:'Evaluate Accuracy',exact:true}).click();
        assert.equal((await (await evaluation).json()).message.period_completed,false);
        await page.getByRole('button',{name:'Preview Retention',exact:true}).waitFor();
        await page.getByRole('button',{name:'Preview Retention',exact:true}).click();
        await page.getByText(/Eligible snapshots in batch/).waitFor();
        await page.setViewportSize({width:390,height:844});
        assert.equal(await page.locator('.pr-forecast-center').isVisible(),true);
        await page.setViewportSize({width:1365,height:900});
        await page.evaluate(() => {
            frappe.route_options = {customer:'Recovery QA Customer A'};
            frappe.set_route('customer-360');
        });
        await page.getByRole('button',{name:'Recovery',exact:true}).waitFor();
        await page.getByRole('button',{name:'Recovery',exact:true}).click();
        await page.locator('.pr-customer-forecast .pr-fc-metric').first().waitFor();
        assert.match(await page.locator('.pr-customer-forecast').innerText(),/Customer Recovery Forecast/);
        const customerResponse = page.waitForResponse(r=>r.url().includes('get_customer_forecast_panel')&&r.status()===200);
        await page.locator('.pr-customer-forecast .pr-fc-horizon').selectOption('7');
        assert.equal((await (await customerResponse).json()).message.customer,'Recovery QA Customer A');
        await page.evaluate(() => {
            frappe.route_options = {customer:'Recovery QA Browser Customer'};
            frappe.container.page.pr360_reload();
        });
        await page.getByRole('button',{name:'Recovery',exact:true}).click();
        await page.locator('.pr-customer-forecast .pr-fc-metric').first().waitFor();
        assert.match(await page.locator('.pr-customer-forecast').innerText(),/250/);
        assert.deepEqual(errors,[], 'Browser JavaScript errors');
        assert.deepEqual(networkErrors,[], 'Unexpected browser HTTP errors');
        console.log('PASS: populated Forecast Center, snapshot save/duplicate/evaluation, horizon, plan, targets, performance, history, retention preview, mobile and Customer 360 forecast/customer switch; zero page errors');
    } finally { await browser.close(); }
})().catch(error=>{console.error(error.message);process.exitCode=1;});
