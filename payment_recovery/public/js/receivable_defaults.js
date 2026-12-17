window.payment_recovery_ui = window.payment_recovery_ui || {};

window.payment_recovery_ui.receivableSettings = function(additional) {
    async function fill(frm, changed) {
        const doc = frm.doc;
        const company = doc.company;
        const request = frm.pr_receivable_request = (frm.pr_receivable_request || 0) + 1;
        const current = () => frm.doc === doc && doc.company === company && frm.pr_receivable_request === request;
        if (changed) {
            await frm.set_value("receivable_account", null);
            if (additional && current()) await frm.set_value("company_currency", null);
        }
        if (!current() || !company || (doc.receivable_account && (!additional || doc.company_currency))) return;
        const result = await frappe.db.get_value("Company", company,
            ["default_receivable_account", "default_currency"]);
        if (!current()) return;
        const values = result.message || {};
        if (additional && !doc.company_currency && values.default_currency) {
            await frm.set_value("company_currency", values.default_currency);
        }
        // The user may have picked an override while the company lookup was pending.
        if (current() && !doc.receivable_account && values.default_receivable_account) {
            await frm.set_value("receivable_account", values.default_receivable_account);
        }
    }

    return {
        setup(frm) {
            frm.set_query("receivable_account", () => ({
                filters: {company: frm.doc.company, account_type: "Receivable", is_group: 0, disabled: 0}
            }));
        },
        refresh(frm) {
            if (additional) {
                frm.set_df_property("company", "read_only", !frm.is_new());
                frm.set_intro(__("Configure additional companies here. Manage the default company in Payment Recovery Settings."));
            }
            return fill(frm, false);
        },
        company(frm) {
            if (additional && !frm.is_new()) return;
            return fill(frm, true);
        }
    };
};
