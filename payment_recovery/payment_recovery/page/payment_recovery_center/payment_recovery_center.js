frappe.pages["payment-recovery-center"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Payment Recovery Center"),
        single_column: true
    });
    const controller = window.payment_recovery_ui.mountCompanyPage({wrapper, page, mount: window.payment_recovery_ui.mountRecovery});
    wrapper.pr_reload = controller.reload;
};

frappe.pages["payment-recovery-center"].on_page_show = function(wrapper) {
    if (wrapper.pr_reload) {
        wrapper.pr_reload();
    }
};
