// Guarded loopback browser verification; never opens an external compose link.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require(process.env.PR_QA_PLAYWRIGHT);
const base = process.env.PR_QA_BASE_URL || 'http://127.0.0.1:18091';
const url = new URL(base);
assert.equal(url.hostname,'127.0.0.1','Public/production browser target refused');
const password = fs.readFileSync(process.env.PR_QA_ADMIN_PASSWORD_FILE,'utf8').trim();
(async () => {
    const browser = await chromium.launch({headless:true,args:['--disable-dev-shm-usage','--disable-gpu']});
    try {
        const context = await browser.newContext({viewport:{width:1365,height:900}});
        const login = await context.request.post(base+'/api/method/login',{form:{usr:'Administrator',pwd:password}});
        assert.equal(login.status(),200);
        const page = await context.newPage();
        const errors=[],failures=[];
        page.on('pageerror',error=>errors.push(error.message));
        page.on('response',response=>{
            const target=new URL(response.url());
            if (target.origin===url.origin && response.status()>=400 && !target.pathname.startsWith('/socket.io/')) {
                failures.push(`${response.status()} ${target.pathname}`);
            }
        });
        // No real message client/provider may be opened by this verification.
        await context.route('**/*',route=>{
            const target=new URL(route.request().url());
            return target.origin===url.origin ? route.continue() : route.abort();
        });
        await page.goto(base+'/app/recovery-communication-center');
        await page.getByText('Manual compose links do not confirm delivery.',{exact:true}).waitFor({timeout:60000});
        const input=page.locator('.pr-customer-picker:visible input');
        await input.fill('Recovery QA Communication Browser');
        await page.getByRole('option').filter({hasText:'Recovery QA Communication Browser'}).first().click();
        await page.getByRole('button',{name:'Create Message Draft',exact:true}).waitFor();
        await page.getByRole('button',{name:'Record Contact Consent',exact:true}).click();
        const consent=page.locator('.modal:visible');
        await consent.locator('input[data-fieldname=consented]').check();
        await consent.locator('textarea[data-fieldname=reason]').fill('Synthetic browser consent evidence; no actual message');
        await consent.getByRole('button',{name:'Record',exact:true}).click();
        await consent.waitFor({state:'hidden'});
        await page.getByRole('button',{name:'Create Message Draft',exact:true}).click();
        const dialog=page.locator('.modal:visible');
        const template=dialog.locator('select[data-fieldname=template]');
        const option=await template.locator('option').filter({hasText:'Synthetic Browser Manual Reminder'}).first().getAttribute('value');
        await template.selectOption(option);
        await dialog.getByText('Dear Recovery QA Communication Browser, outstanding PKR 500.00.',{exact:true}).waitFor();
        await dialog.getByRole('button',{name:'Save Draft',exact:true}).click();
        await page.waitForURL(/recovery-communication-message\//,{timeout:60000});
        await page.getByRole('button',{name:'Prepare Manual Message',exact:true}).waitFor();
        const draftName=new URL(page.url()).pathname.split('/').pop();
        const center=await context.request.get(base+'/api/method/payment_recovery.communication.center.get_center',
            {params:{customer:'Recovery QA Communication Browser'}});
        assert.equal(center.status(),200);
        const account=(await center.json()).message.recovery_account;
        await page.goto(base+'/app/customer-recovery-account/'+account);
        await page.getByRole('button',{name:'Communications',exact:true}).click();
        await page.getByRole('button',{name:'Create Message Draft',exact:true}).waitFor();
        const promises=await context.request.get(base+'/api/resource/Customer%20Payment%20Commitment',
            {params:{fields:JSON.stringify(['name']),filters:JSON.stringify([['recovery_account','=',account],
                ['commitment_title','=','Synthetic communication browser context promise']])}});
        assert.equal(promises.status(),200);
        const commitment=(await promises.json()).data[0].name;
        await page.goto(base+'/app/customer-payment-commitment/'+commitment);
        await page.getByRole('button',{name:'Communications',exact:true}).click();
        await page.getByRole('button',{name:'Create Message Draft',exact:true}).waitFor();
        const previewRequest=page.waitForRequest(request => request.url().includes('service.preview_manual')
            && new URLSearchParams(request.postData() || '').get('commitment')===commitment);
        await page.getByRole('button',{name:'Create Message Draft',exact:true}).click();
        await previewRequest;
        const promiseDialog=page.locator('.modal:visible');
        await promiseDialog.locator('.modal-header .btn-modal-close').click();
        await promiseDialog.waitFor({state:'hidden'});
        await page.getByLabel('Status',{exact:true}).selectOption('Draft');
        await page.getByLabel('Channel',{exact:true}).selectOption('WhatsApp');
        await page.setViewportSize({width:390,height:844});
        await page.getByText('Manual compose links do not confirm delivery.',{exact:true}).waitFor();
        const policies=await context.request.get(base+'/api/resource/Recovery%20Communication%20Policy',
            {params:{fields:JSON.stringify(['name','enabled','enable_escalation'])}});
        assert.equal(policies.status(),200);
        const configuration=(await policies.json()).data[0];
        assert.ok(configuration);
        const csrfHeaders={'X-Frappe-CSRF-Token':await page.evaluate(() => frappe.csrf_token)};
        const policyUrl=base+'/api/resource/Recovery%20Communication%20Policy/'+configuration.name;
        let reviewedEscalation=null;
        try {
            const escalations=await context.request.put(policyUrl,{headers:csrfHeaders,data:{enable_escalation:1}});
            assert.equal(escalations.status(),200);
            await page.goto(base+'/app/recovery-communication-center');
            await page.getByText('Manual compose links do not confirm delivery.',{exact:true}).waitFor();
            await page.locator('.pr-customer-picker:visible input').fill('Recovery QA Communication Browser');
            await page.getByRole('option').filter({hasText:'Recovery QA Communication Browser'}).first().click();
            await page.getByRole('button',{name:'Open Escalation',exact:true}).click();
            const escalation=page.locator('.modal:visible');
            const rules=escalation.locator('select[data-fieldname=rule]');
            const rule=await rules.locator('option').filter({hasText:'Synthetic Browser Inactivity Escalation'}).first().getAttribute('value');
            await rules.selectOption(rule);
            await escalation.getByText('Select a verified source condition.',{exact:true}).waitFor();
            await escalation.locator('textarea[data-fieldname=reason]').fill('Synthetic browser escalation; no external contact');
            await escalation.getByRole('button',{name:'Open',exact:true}).click();
            await page.waitForURL(/recovery-escalation\//,{timeout:60000});
            await page.waitForFunction(() => window.cur_frm?.doctype==='Recovery Escalation' && !cur_frm.is_new());
            reviewedEscalation=await page.evaluate(() => cur_frm.doc.name);
            const review=async (action,status) => {
                await page.waitForFunction(label => Boolean(window.cur_frm?.custom_buttons?.[label]),action);
                const button=page.getByRole('button',{name:action,exact:true});
                if (await button.isVisible()) await button.click();
                else {
                    await page.getByRole('button',{name:'Menu',exact:true}).click();
                    await page.getByRole('menuitem',{name:action,exact:true}).click();
                }
                const prompt=page.locator('.modal:visible');
                await prompt.locator('textarea[data-fieldname=reason]').fill('Synthetic browser '+action);
                await prompt.getByRole('button',{name:'Submit',exact:true}).click();
                await prompt.waitFor({state:'hidden'});
                await page.waitForFunction(expected => window.cur_frm?.doc.status===expected,status);
            };
            if (await page.evaluate(() => cur_frm.doc.status)==='Resolved') await review('Reopen','Open');
            if (await page.evaluate(() => cur_frm.doc.status)==='Open') await review('Acknowledge','Acknowledged');
            await review('Resolve','Resolved');
            const disabled=await context.request.put(policyUrl,{headers:csrfHeaders,data:{enabled:0}});
            assert.equal(disabled.status(),200);
            await page.goto(base+'/app/recovery-communication-center');
            await page.getByText('Recovery communication is disabled.',{exact:true}).waitFor({timeout:60000});
            assert.equal(await page.getByRole('button',{name:'Create Message Draft',exact:true}).count(),0);
        } finally {
            const restored=await context.request.put(policyUrl,{headers:csrfHeaders,data:{enabled:configuration.enabled,enable_escalation:configuration.enable_escalation}});
            assert.equal(restored.status(),200);
        }
        if (process.env.PR_QA_AUDITOR_PASSWORD_FILE) {
            const auditor=await browser.newContext({viewport:{width:1365,height:900}});
            await auditor.route('**/*',route => new URL(route.request().url()).origin===url.origin ? route.continue() : route.abort());
            const password=fs.readFileSync(process.env.PR_QA_AUDITOR_PASSWORD_FILE,'utf8').trim();
            const login=await auditor.request.post(base+'/api/method/login',{form:{usr:'recovery.qa.http.auditor@example.invalid',pwd:password}});
            assert.equal(login.status(),200);
            const auditPage=await auditor.newPage();
            auditPage.on('pageerror',error=>errors.push(error.message));
            auditPage.on('response',response=>{
                const target=new URL(response.url());
                if (target.origin===url.origin && response.status()>=400 && !target.pathname.startsWith('/socket.io/')) failures.push(`${response.status()} ${target.pathname}`);
            });
            await auditPage.goto(base+'/app/recovery-communication-center');
            await auditPage.getByText('Manual compose links do not confirm delivery.',{exact:true}).waitFor({timeout:60000});
            const picker=auditPage.locator('.pr-customer-picker:visible input');
            await picker.fill('Recovery QA Communication Browser');
            await auditPage.getByRole('option').filter({hasText:'Recovery QA Communication Browser'}).first().click();
            await auditPage.getByText('Manual compose links do not confirm delivery.',{exact:true}).waitFor();
            assert.equal(await auditPage.getByRole('button',{name:'Create Message Draft',exact:true}).count(),0);
            assert.equal(await auditPage.getByRole('button',{name:'Record Contact Consent',exact:true}).count(),0);
            const messageActions=auditPage.waitForResponse(response => response.url().includes('service.get_message_actions'));
            await auditPage.goto(base+'/app/recovery-communication-message/'+draftName);
            const messageResponse=await messageActions;
            assert.equal(messageResponse.status(),200);
            assert.deepEqual((await messageResponse.json()).message,{manual:false,queue:false,cancel:false,acknowledge:false});
            const escalationActions=auditPage.waitForResponse(response => response.url().includes('escalation.get_escalation_actions'));
            await auditPage.goto(base+'/app/recovery-escalation/'+reviewedEscalation);
            const escalationResponse=await escalationActions;
            assert.equal(escalationResponse.status(),200);
            assert.deepEqual((await escalationResponse.json()).message,[]);
            await auditor.close();
        }
        assert.deepEqual(errors,[]);
        assert.deepEqual(failures,[]);
        console.log('PASS: communication page, scoped customer selection, consent controls, approved template preview, persisted draft, account/promise navigation, filters, mobile, manual escalation/review, disabled policy and optional read-only auditor; zero page errors; no compose link opened');
        await context.close();
    } catch (error) {
        if (process.env.PR_QA_SCREENSHOT_FILE) {
            const pages=browser.contexts().flatMap(context=>context.pages());
            if (pages[0]) await pages[0].screenshot({path:process.env.PR_QA_SCREENSHOT_FILE,fullPage:true});
        }
        throw error;
    } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exit(1);});
