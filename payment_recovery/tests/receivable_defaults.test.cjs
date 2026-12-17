const {test} = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const vm = require("node:vm");

function setup(additional = false) {
    const window = {};
    const frappe = {db:{get_value: async (_, company) => ({message:{
        default_receivable_account: "AR-" + company, default_currency:"PKR"
    }})}};
    vm.runInNewContext(fs.readFileSync(path.join(__dirname,"../public/js/receivable_defaults.js"),"utf8"),
        {window,frappe,__:v=>v});
    const frm = {doc:{company:"A"},is_new:()=>true,set_df_property(){},set_intro(){},
        async set_value(key,value) { this.doc[key] = value; }};
    return {frm,frappe,events:window.payment_recovery_ui.receivableSettings(additional)};
}

for (const additional of [false,true]) {
    test("receivable default, override and company switch, additional=" + additional, async () => {
        const {frm,events} = setup(additional);
        await events.refresh(frm);
        assert.equal(frm.doc.receivable_account,"AR-A");
        if (additional) assert.equal(frm.doc.company_currency,"PKR");
        frm.doc.receivable_account = "Manual";
        await events.refresh(frm);
        assert.equal(frm.doc.receivable_account,"Manual");
        frm.doc.company = "B";
        await events.company(frm);
        assert.equal(frm.doc.receivable_account,"AR-B");
    });
}

test("late responses cannot replace a manual selection or cross companies", async () => {
    const {frm,events,frappe} = setup();
    let finish;
    frappe.db.get_value = () => new Promise(resolve => {finish = resolve;});
    for (const switchCompany of [false,true]) {
        frm.doc.receivable_account = null;
        const pending = events.refresh(frm);
        if (switchCompany) frm.doc.company = "B";
        else frm.doc.receivable_account = "Manual";
        finish({message:{default_receivable_account:"AR-A"}});
        await pending;
        assert.equal(frm.doc.receivable_account,switchCompany ? null : "Manual");
    }
});
