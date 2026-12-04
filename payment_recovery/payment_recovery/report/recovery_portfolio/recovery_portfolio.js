frappe.query_reports['Recovery Portfolio'] = {
    filters: [
        {fieldname: 'company', label: __('Company'), fieldtype: 'Link', options: 'Company'},
        {fieldname: 'as_of', label: __('As Of'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'customer', label: __('Customer'), fieldtype: 'Link', options: 'Customer'},
        {fieldname: 'officer', label: __('Current Portfolio Officer'), fieldtype: 'Link', options: 'User'},
        {fieldname: 'priority', label: __('Current Priority'), fieldtype: 'Select', options: '\nNormal\nHigh\nCritical'},
        {fieldname: 'status', label: __('Current Recovery Status'), fieldtype: 'Select', options: '\nActive\nOn Hold\nSettled\nExcluded'},
        {fieldname: 'group_by', label: __('Group By'), fieldtype: 'Select', options: '\ncustomer\nofficer\npriority\nstatus'},
        {fieldname: 'page', label: __('Page'), fieldtype: 'Int', default: 1},
        {fieldname: 'page_size', label: __('Page Size'), fieldtype: 'Int', default: 50}
    ]
};
