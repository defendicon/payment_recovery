/* Optional recovery sales exceptions. Native save/submit remains authoritative. */
(() => {
    const api = 'payment_recovery.enforcement.';
    let dialogSequence = 0;
    for (const doctype of ['Sales Order', 'Delivery Note', 'Sales Invoice']) {
        frappe.ui.form.on(doctype, {
            async refresh(frm) {
                const sequence = (frm._recovery_sales_sequence || 0) + 1;
                frm._recovery_sales_sequence = sequence;
                if (frm.is_new()) return;
                const name = frm.doc.name, company = frm.doc.company, customer = frm.doc.customer;
                const current = () => cur_frm === frm && frm.doc.name === name &&
                    frm.doc.company === company && frm.doc.customer === customer &&
                    frappe.get_route()[0] === 'Form' && frappe.get_route()[1] === doctype &&
                    frappe.get_route()[2] === name &&
                    frm._recovery_sales_sequence === sequence;
                let state;
                try {
                    const response = await frappe.call({method: api + 'api.get_document_state', type: 'GET',
                        args: {sales_doctype: doctype, sales_document: name}});
                    state = response.message;
                } catch (_) { return; }
                if (!current() || !state?.can_request) return;
                frm.add_custom_button(__('Request Recovery Exception'), () => {
                    if (!current() || frm.is_dirty()) {
                        frappe.msgprint(__('Save the current draft before requesting an exception.'));
                        return;
                    }
                    const dialog = new frappe.ui.Dialog({title: __('Request Recovery Exception'), fields: [
                        {fieldname: 'maximum_exposure', fieldtype: 'Currency', label: __('Maximum Total Exposure'), reqd: 1,
                            options: 'currency',
                            description: __('Company currency: {0}. Bound the total exposure permitted for this one document.', [state.currency])},
                        {fieldname: 'valid_until', fieldtype: 'Date', label: __('Valid Until'), reqd: 1,
                            default: frappe.boot.server_date},
                        {fieldname: 'reason', fieldtype: 'Small Text', label: __('Business Justification'), reqd: 1}
                    ], primary_action_label: __('Request Approval'), async primary_action(values) {
                        if (!current() || frm.is_dirty()) {
                            dialog.hide();
                            frappe.msgprint(__('The draft changed. Save and request a fresh exception.'));
                            return;
                        }
                        dialog.disable_primary_action();
                        try {
                            const response = await frappe.call({method: api + 'exceptions.request_exception', type: 'POST',
                                args: {maximum_exposure: values.maximum_exposure, valid_until: values.valid_until,
                                    reason: values.reason, sales_doctype: doctype, sales_document: name}});
                            dialog.hide();
                            if (current()) frappe.msgprint(__('Exception {0} awaits a different authorized manager.',
                                [frappe.utils.escape_html(response.message.exception)]));
                        } finally { dialog.enable_primary_action(); }
                    }});
                    // Dialog controls have no native document. Bind company
                    // currency explicitly rather than the sales document's FX
                    // currency or the site's default formatter.
                    dialog.fields_dict.maximum_exposure.get_doc = () => ({currency: state.currency});
                    const routeEvent = 'change.recovery_sales_dialog_' + (++dialogSequence);
                    frappe.router.on(routeEvent, () => {
                        if (!current()) dialog.hide();
                    });
                    // Bootstrap ignores hide during its opening transition.
                    // Recheck after shown so rapid navigation cannot strand a
                    // dialog on a different document.
                    dialog.on_page_show = () => {
                        if (!current()) dialog.hide();
                    };
                    // Frappe's emitter off() wraps its handler in a new function,
                    // including when omitted. Remove only our jQuery namespace.
                    dialog.onhide = () => frappe.router.jq.off(routeEvent);
                    dialog.show();
                }, __('Recovery'));
            }
        });
    }
})();
