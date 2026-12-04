frappe.query_reports['Recovery Operations'] = {
    filters: [
        {fieldname: 'dataset', label: __('Dataset'), fieldtype: 'Select', options: 'commitments\nagreements\nadvances\nallocations\ncredit_positions\ncredit_holds\ntemporary_credit\ncredit_approvals\ncommunications\nescalations\ncredit_risk\nfinancial_reviews', default: 'commitments', reqd: 1},
        {fieldname: 'company', label: __('Company'), fieldtype: 'Link', options: 'Company'},
        {fieldname: 'from_date', label: __('From Date'), fieldtype: 'Date', default: frappe.datetime.add_days(frappe.boot.server_date, -29), reqd: 1},
        {fieldname: 'to_date', label: __('To Date'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'as_of', label: __('As Of'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'customer', label: __('Customer'), fieldtype: 'Link', options: 'Customer'},
        {fieldname: 'officer', label: __('Current Portfolio Officer'), fieldtype: 'Link', options: 'User'},
        {fieldname: 'priority', label: __('Current Priority'), fieldtype: 'Select', options: '\nNormal\nHigh\nCritical'},
        {fieldname: 'group_by', label: __('Group By'), fieldtype: 'Select', options: '\ncustomer\nofficer\nstatus'},
        {fieldname: 'page', label: __('Page'), fieldtype: 'Int', default: 1},
        {fieldname: 'page_size', label: __('Page Size'), fieldtype: 'Int', default: 50}
    ]
};
