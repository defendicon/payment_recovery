frappe.ui.form.on('Recovery Sales Exception', {
    refresh(frm) {
        if (frm.doc.status !== 'Pending' || frm.doc.requested_by === frappe.session.user ||
            !frappe.user.has_role(['Payment Recovery Manager', 'Payment Recovery Administrator', 'System Manager'])) return;
        const name = frm.doc.name;
        for (const decision of ['Approved', 'Rejected']) {
            frm.add_custom_button(__(decision === 'Approved' ? 'Approve' : 'Reject'), () => {
                frappe.prompt([{fieldname: 'reason', fieldtype: 'Small Text', label: __('Decision Reason'), reqd: 1}],
                    async values => {
                        if (cur_frm !== frm || frm.doc.name !== name || frm.doc.status !== 'Pending') return;
                        await frappe.call({method: 'payment_recovery.enforcement.exceptions.review_exception', type: 'POST',
                            args: {exception: name, decision, reason: values.reason}});
                        if (cur_frm === frm && frm.doc.name === name) await frm.reload_doc();
                    }, __(decision), __('Confirm'));
            });
        }
    }
});
