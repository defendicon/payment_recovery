frappe.ui.form.on('Recovery Sales Policy', {
    refresh(frm) {
        frm.set_df_property('company', 'read_only', !frm.is_new());
        frm.set_intro(__('New policies default to OFF. Warning records the decision; Block rejects submission. Native ERPNext checks still apply. Enable only after company policy approval.'));
    }
});
