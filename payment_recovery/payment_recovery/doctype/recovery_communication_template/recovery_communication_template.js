frappe.ui.form.on('Recovery Communication Template', {
    refresh(frm) {
        if (frm.is_new() || frm.doc.approved || frm.doc.disabled) return;
        frm.add_custom_button(__('Approve Template'),async () => {
            await frappe.call({method:'payment_recovery.communication.service.approve_template',
                args:{template:frm.doc.name},freeze:true});
            frm.reload_doc();
        });
    }
});
