frappe.ui.form.on('Recovery Communication Message', {
    async refresh(frm) {
        if (frm.is_new()) return;
        const name=frm.doc.name;
        const sequence=frm.pr_message_sequence=(frm.pr_message_sequence || 0)+1;
        const current=() => frm.doc.name===name && sequence===frm.pr_message_sequence
            && window.cur_frm===frm && frappe.get_route()[0]==='Form';
        const response=await frappe.call({method:'payment_recovery.communication.service.get_message_actions',args:{message:name}});
        if (!current()) return;
        const actions=response.message;
        if (actions.cancel) frm.add_custom_button(__('Cancel Message'),() => {
            frappe.prompt({fieldname:'reason',label:__('Cancellation reason'),fieldtype:'Small Text',reqd:1},async values => {
                if (!current()) return;
                await frappe.call({method:'payment_recovery.communication.service.cancel_message',args:{message:name,reason:values.reason},freeze:true});
                if (current()) frm.reload_doc();
            });
        });
        if (actions.queue) frm.add_custom_button(__('Queue Provider Delivery'),() => {
            frappe.confirm(__('Queue this message for the configured provider?'),async () => {
                if (!current()) return;
                await frappe.call({method:'payment_recovery.communication.service.queue_manual',args:{message:name},freeze:true});
                if (current()) frm.reload_doc();
            });
        });
        if (actions.manual) {
            frm.add_custom_button(__('Prepare Manual Message'),() => {
                frappe.confirm(__('Prepare a compose link? Opening the link does not confirm delivery.'),async () => {
                    if (!current()) return;
                    const response = await frappe.call({method:'payment_recovery.communication.service.initiate_manual',
                        args:{message:name},freeze:true});
                    if (!current()) return;
                    const result = response.message;
                    if (result.status === 'SUPPRESSED') {
                        frappe.msgprint(__('Message suppressed: {0}',[result.reason])); return;
                    }
                    const url = result.compose_url || '';
                    if (!/^https:\/\/wa\.me\/[0-9]+\?/.test(url) && !/^mailto:[^\s]+\?/.test(url) && !/^sms:\+[0-9]+\?/.test(url)) {
                        frappe.msgprint(__('Invalid compose link.')); return;
                    }
                    const dialog = window.payment_recovery_ui.makeDialog({title:__('Manual Message'),fields:[{fieldname:'link',fieldtype:'HTML'}]});
                    $('<p>').text(__('Delivery remains unverified until you record a customer response.')).appendTo(dialog.fields_dict.link.$wrapper);
                    $('<a>').attr({href:url,target:'_blank',rel:'noopener noreferrer'}).addClass('btn btn-primary')
                        .text(__('Open Composer')).appendTo(dialog.fields_dict.link.$wrapper);
                    dialog.show();
                    if (current()) frm.reload_doc();
                });
            });
        }
        if (actions.acknowledge) frm.add_custom_button(__('Record Acknowledgment'),() => {
            frappe.prompt({fieldname:'reason',label:__('Customer response / evidence'),fieldtype:'Small Text',reqd:1},async values => {
                if (!current()) return;
                await frappe.call({method:'payment_recovery.communication.service.acknowledge_manual',
                    args:{message:name,reason:values.reason},freeze:true});
                if (current()) frm.reload_doc();
            });
        });
    }
});
