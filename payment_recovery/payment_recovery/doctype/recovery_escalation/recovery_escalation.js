frappe.ui.form.on('Recovery Escalation', {
    async refresh(frm) {
        if (frm.is_new()) return;
        const name=frm.doc.name;
        const sequence=frm.pr_escalation_sequence=(frm.pr_escalation_sequence || 0)+1;
        const current=() => frm.doc.name===name && sequence===frm.pr_escalation_sequence
            && window.cur_frm===frm && frappe.get_route()[0]==='Form';
        const response=await frappe.call({method:'payment_recovery.communication.escalation.get_escalation_actions',
            args:{escalation:name}});
        if (!current()) return;
        (response.message || []).forEach(action => frm.add_custom_button(__(action),() => {
            frappe.prompt({fieldname:'reason',label:__('Review reason'),fieldtype:'Small Text',reqd:1},async values => {
                if (!current()) return;
                await frappe.call({method:'payment_recovery.communication.escalation.review_escalation',
                    args:{escalation:name,action,reason:values.reason},freeze:true});
                if (current()) frm.reload_doc();
            });
        }));
    }
});
