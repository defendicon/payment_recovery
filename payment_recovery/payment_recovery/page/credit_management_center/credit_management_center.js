frappe.pages["credit-management-center"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Credit Management Center"),
        single_column: true
    });
    const controller = window.payment_recovery_ui.mountCompanyPage({wrapper, page, mount: window.payment_recovery_ui.mountCredit});
    wrapper.pr_credit_reload = controller.reload;
};

frappe.pages["credit-management-center"].on_page_show =
    function(wrapper) {

        if (wrapper.pr_credit_reload) {

            wrapper.pr_credit_reload();
        }
    };
