frappe.query_reports['Recovery Sales Decisions'] = {
    async onload(report) {
        if (!report._recovery_sales_native_refresh) {
            report._recovery_sales_native_refresh = report.refresh.bind(report);
            report.refresh = (...args) => {
                if (report.report_name === 'Recovery Sales Decisions') {
                    const route = frappe.get_route();
                    if (route[0] !== 'query-report' || route[1] !== report.report_name) return Promise.resolve();
                    if (!report.get_filter_value('company')) {
                        report.toggle_report(false);
                        report.hide_loading_screen();
                        report.toggle_message(true, __('Select an authorized recovery company.'));
                        return Promise.resolve();
                    }
                }
                return report._recovery_sales_native_refresh(...args);
            };
        }
        const sequence = (report._recovery_sales_load || 0) + 1;
        report._recovery_sales_load = sequence;
        const response = await frappe.call({method:'payment_recovery.configuration.api.get_companies',type:'GET'});
        if (frappe.query_report !== report || report.report_name !== 'Recovery Sales Decisions' ||
                report._recovery_sales_load !== sequence ||
                frappe.get_route()[0] !== 'query-report' || frappe.get_route()[1] !== report.report_name) return;
        const companies = (response.message.companies || []).map(row => row.company);
        const company = report.get_filter('company');
        company.df.get_query = () => ({filters:{name:['in',companies]}});
        if (!company.get_value() && companies.length) {
            // onload is awaited before native report refresh; setting the control
            // directly preserves that no-refresh boundary during initialization.
            await company.set_value(response.message.default_company || companies[0]);
        }
    },
    filters: [
        {fieldname:'company',label:__('Company'),fieldtype:'Link',options:'Company',reqd:1},
        {fieldname:'from_date',label:__('From Date'),fieldtype:'Date',default:frappe.datetime.add_days(frappe.boot.server_date,-30),reqd:1},
        {fieldname:'to_date',label:__('To Date'),fieldtype:'Date',default:frappe.boot.server_date,reqd:1},
        {fieldname:'customer',label:__('Customer'),fieldtype:'Link',options:'Customer'},
        {fieldname:'sales_doctype',label:__('Document Type'),fieldtype:'Select',options:'\nSales Order\nDelivery Note\nSales Invoice'},
        {fieldname:'sales_document',label:__('Document'),fieldtype:'Data'},
        {fieldname:'outcome',label:__('Outcome'),fieldtype:'Select',options:'\nALLOW\nWARN\nBLOCK\nEXCEPTION'},
        {fieldname:'page',label:__('Page'),fieldtype:'Int',default:1},
        {fieldname:'page_size',label:__('Page Size'),fieldtype:'Int',default:50}
    ]
};
