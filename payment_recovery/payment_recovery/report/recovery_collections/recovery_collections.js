frappe.query_reports['Recovery Collections'] = {
    filters: [
        {fieldname: 'company', label: __('Company'), fieldtype: 'Link', options: 'Company'},
        {fieldname: 'from_date', label: __('From Date'), fieldtype: 'Date', default: frappe.datetime.add_days(frappe.boot.server_date, -29), reqd: 1},
        {fieldname: 'to_date', label: __('To Date'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'as_of', label: __('As Of'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'customer', label: __('Customer'), fieldtype: 'Link', options: 'Customer'},
        {fieldname: 'officer', label: __('Historical Officer or Attribution Category'), fieldtype: 'Data'},
        {fieldname: 'priority', label: __('Current Priority'), fieldtype: 'Select', options: '\nNormal\nHigh\nCritical'},
        {fieldname: 'payment_mode', label: __('Payment Mode'), fieldtype: 'Link', options: 'Mode of Payment'},
        {fieldname: 'purpose_code', label: __('Confirmed Purpose'), fieldtype: 'Select', options: '\nGENERAL_RECOVERY\nSPECIFIC_INVOICE\nOPENING_BALANCE\nSPECIAL_SETTLEMENT\nOTHER'},
        {fieldname: 'group_by', label: __('Group By'), fieldtype: 'Select', options: '\ncustomer\nofficer\nday\npurpose\npayment_mode'},
        {fieldname: 'page', label: __('Page'), fieldtype: 'Int', default: 1},
        {fieldname: 'page_size', label: __('Page Size'), fieldtype: 'Int', default: 50}
    ]
};
