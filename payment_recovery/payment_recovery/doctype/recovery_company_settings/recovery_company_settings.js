frappe.ui.form.on('Recovery Company Settings', {
    setup(frm) {
        frm.set_query('receivable_account', () => ({
            filters: {company: frm.doc.company, account_type: 'Receivable', is_group: 0}
        }));
    },
    refresh(frm) {
        frm.set_df_property('company', 'read_only', !frm.is_new());
        frm.set_intro(__('Configure additional companies here. Manage the default company in Payment Recovery Settings.'));
    },
    async company(frm) {
        if (!frm.is_new()) return;
        const company = frm.doc.company;
        const name = frm.doc.name;
        await frm.set_value({receivable_account: null, company_currency: null});
        if (!company) return;
        const result = await frappe.db.get_value('Company', company, 'default_currency');
        if (frm.doc.name === name && frm.doc.company === company) {
            await frm.set_value('company_currency', result.message?.default_currency || null);
        }
    }
});
