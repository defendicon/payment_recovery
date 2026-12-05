// Real native sales/exception forms, private synthetic loopback only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = 'http://127.0.0.1:18091';
const order = process.env.PR_QA_SALES_ORDER;
assert.ok(order && process.env.PR_QA_REVIEWER && process.env.PR_QA_REVIEWER_PASSWORD);
(async () => {
    const browser = await chromium.launch({headless:true,args:['--disable-dev-shm-usage','--disable-gpu']});
    const deadline = setTimeout(() => browser.close(), 100000);
    const errors = [], failures = [];
    const observe = page => {
        page.on('pageerror', e => errors.push(e.message));
        page.on('response', r => {
            const u = new URL(r.url());
            if (u.origin === base && r.status() >= 400 && !u.pathname.startsWith('/socket.io/'))
                failures.push(`${r.status()} ${u.pathname}`);
        });
    };
    try {
        const admin = await browser.newContext({viewport:{width:1365,height:900}});
        assert.equal((await admin.request.post(base+'/api/method/login', {form:{usr:'Administrator',
            pwd:fs.readFileSync(process.env.PR_QA_ADMIN_PASSWORD_FILE,'utf8').trim()}})).status(),200);
        const page = await admin.newPage(); observe(page);
        await page.goto(base+'/app/sales-order/'+encodeURIComponent(order));
        await page.waitForFunction(name => cur_frm?.doc?.name === name &&
            cur_frm.custom_buttons?.['Request Recovery Exception'], order);
        await page.getByRole('button',{name:'Recovery',exact:true}).click();
        await page.getByRole('menuitem',{name:'Request Recovery Exception',exact:true}).click();
        const modal = page.locator('.modal:visible');
        await modal.locator('[data-fieldname="maximum_exposure"] input').waitFor({state:'visible'});
        await page.waitForFunction(() => cur_dialog?.fields_dict?.maximum_exposure);
        assert.equal(await page.evaluate(() => frappe.meta.get_field_currency(
            cur_dialog.fields_dict.maximum_exposure.df,
            cur_dialog.fields_dict.maximum_exposure.get_doc())), 'PKR');
        await modal.locator('[data-fieldname="maximum_exposure"] input').fill('100');
        await modal.locator('[data-fieldname="reason"] textarea').fill('Synthetic browser document exception');
        const response = page.waitForResponse(r => r.url().includes('exceptions.request_exception') && r.request().method()==='POST');
        await modal.getByRole('button',{name:'Request Approval',exact:true}).click();
        const requested = await (await response).json();
        const exception = requested.message.exception;
        assert.ok(exception);
        await page.locator('.modal:visible .msgprint-dialog').waitFor({state:'visible'});
        await page.locator('.modal:visible .msgprint-dialog .btn-modal-close').click();
        await page.locator('.modal:visible').waitFor({state:'hidden'});

        const reviewer = await browser.newContext({viewport:{width:1365,height:900}});
        assert.equal((await reviewer.request.post(base+'/api/method/login',{form:{
            usr:process.env.PR_QA_REVIEWER,pwd:process.env.PR_QA_REVIEWER_PASSWORD}})).status(),200);
        const review = await reviewer.newPage(); observe(review);
        await review.goto(base+'/app/recovery-sales-exception/'+encodeURIComponent(exception));
        await review.waitForFunction(name => cur_frm?.doc?.name===name && cur_frm.doc.status==='Pending',exception);
        assert.equal(await review.evaluate(() => cur_frm.fields_dict.maximum_exposure.df.options),'currency');
        await review.getByRole('button',{name:'Approve',exact:true}).click();
        await review.locator('.modal:visible [data-fieldname="reason"] textarea').fill('Independent synthetic browser approval');
        await review.locator('.modal:visible').getByRole('button',{name:'Confirm',exact:true}).click();
        await review.waitForFunction(() => cur_frm.doc.status==='Approved');
        await review.setViewportSize({width:390,height:844});
        assert.equal(await review.locator('.layout-main-section .form-layout:visible').isVisible(),true);
        assert.equal(await review.evaluate(() => cur_frm.doc.requested_by!==frappe.session.user),true);
        // A dialog opened on one draft must not submit after leaving that form.
        let submittedRequests = 0;
        page.on('request', request => {
            if (request.url().includes('exceptions.request_exception') && request.method()==='POST') submittedRequests++;
        });
        await page.getByRole('button',{name:'Recovery',exact:true}).click();
        await page.getByRole('menuitem',{name:'Request Recovery Exception',exact:true}).click();
        const stale = page.locator('.modal:visible');
        await stale.locator('[data-fieldname="maximum_exposure"] input').fill('100');
        await stale.locator('[data-fieldname="reason"] textarea').fill('Stale draft must never request approval');
        await page.evaluate(() => { void frappe.set_route('List','Sales Order'); });
        await page.waitForFunction(() => frappe.get_route()[0]==='List');
        // The request dialog dismisses itself when its source route changes.
        await page.locator('.modal:visible').waitFor({state:'hidden'});
        assert.equal(submittedRequests,0);

        await page.goto(base+'/app/payment-recovery');
        await page.getByText('Recovery Sales Decisions',{exact:true}).first().click();
        await page.waitForFunction(() => frappe.query_report?.report_name==='Recovery Sales Decisions' &&
            frappe.query_report.get_filter?.('customer'));
        await page.waitForFunction(() => frappe.query_report.get_filter_value('company') &&
            !frappe.query_report._no_refresh && frappe.query_report.last_ajax?.readyState===4);
        const reportResponse=page.waitForResponse(r => {
            const u=new URL(r.url());
            if (!u.pathname.endsWith('frappe.desk.query_report.run') || r.status()!==200) return false;
            const filters=JSON.parse(u.searchParams.get('filters')||'{}');
            return filters.sales_document===process.env.PR_QA_BLOCKED_ORDER;
        });
        await page.evaluate(values => { void frappe.query_report.set_filter_value(values); },{
            company:process.env.PR_QA_SALES_COMPANY,customer:process.env.PR_QA_SALES_CUSTOMER,
            sales_doctype:'Sales Order',sales_document:process.env.PR_QA_BLOCKED_ORDER});
        await reportResponse;
        await page.waitForFunction(() => frappe.query_report.data?.some(row => row.outcome==='BLOCK' &&
            row.approved_limit===null));
        await page.setViewportSize({width:390,height:844});
        // Native report data is assigned before async Datatable rendering.
        await page.locator('.report-wrapper').waitFor({state:'visible'});
        assert.equal(await page.locator('.report-wrapper').isVisible(),true);
        let clearedCompanyRequests=0;
        const observeEmpty=request => {
            if (request.url().includes('frappe.desk.query_report.run')) clearedCompanyRequests++;
        };
        page.on('request',observeEmpty);
        await page.evaluate(async () => {
            await frappe.query_report.get_filter('company').set_value('');
            await frappe.query_report.refresh();
        });
        assert.equal(clearedCompanyRequests,0);
        assert.equal(await page.getByText('Select an authorized recovery company.',{exact:true}).isVisible(),true);
        page.off('request',observeEmpty);
        // Native forms display approved evidence; financial submission is verified
        // separately through real HTTP and independent-session native tests.
        await page.evaluate(() => frappe.new_doc('Recovery Sales Policy'));
        await page.waitForFunction(() => cur_frm?.doc?.doctype==='Recovery Sales Policy' && cur_frm.is_new());
        assert.deepEqual(await page.evaluate(() => [cur_frm.doc.sales_order_mode,
            cur_frm.doc.delivery_note_mode,cur_frm.doc.sales_invoice_mode]),['OFF','OFF','OFF']);
        assert.deepEqual(errors,[]); assert.deepEqual(failures,[]);
        console.log('PASS native saved sales request, separate named reviewer/mobile, stale dialog rejection, Workspace/native history report/unknown limit/mobile and new policy OFF defaults; no browser sales submission or external messages');
    } finally { clearTimeout(deadline); await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
