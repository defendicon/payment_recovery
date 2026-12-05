// Native form navigation preserves customer/promise context; the center checks scope.
['Customer Recovery Account','Customer Payment Commitment'].forEach(doctype => {
    frappe.ui.form.on(doctype, {refresh(frm) {
        if (frm.is_new() || !frm.doc.customer) return;
        frm.add_custom_button(__('Communications'),() => {
            frappe.route_options={company:frm.doc.company, communication_customer:frm.doc.customer,
                communication_commitment:doctype==='Customer Payment Commitment' ? frm.doc.name : null};
            frappe.set_route('recovery-communication-center');
        });
    }});
});
