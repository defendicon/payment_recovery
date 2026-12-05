frappe.query_reports['Recovery Consolidated Analytics'] = {
    filters: [
        {fieldname: 'dataset', label: __('Dataset'), fieldtype: 'Select',
            options: 'collections\nportfolio\ncommitments', default: 'collections', reqd: 1},
        {fieldname: 'companies', label: __('Companies'), fieldtype: 'MultiSelectList',
            get_data: async function(search) {
                const response = await frappe.call({method: 'payment_recovery.configuration.api.get_companies', type: 'GET'});
                return (response.message.companies || []).filter(row => row.company.toLowerCase()
                    .includes(String(search || '').toLowerCase())).map(row => ({value: row.company,
                        description: row.currency}));
            }},
        {fieldname: 'from_date', label: __('From Date'), fieldtype: 'Date', default: frappe.datetime.add_days(frappe.boot.server_date, -29), reqd: 1},
        {fieldname: 'to_date', label: __('To Date'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'as_of', label: __('As Of'), fieldtype: 'Date', default: frappe.boot.server_date, reqd: 1},
        {fieldname: 'customer', label: __('Customer'), fieldtype: 'Link', options: 'Customer'},
        {fieldname: 'officer', label: __('Officer'), fieldtype: 'Link', options: 'User'},
        {fieldname: 'priority', label: __('Current Priority'), fieldtype: 'Select', options: '\nNormal\nHigh\nCritical'}
    ]
};
