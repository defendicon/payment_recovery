frappe.pages['recovery-configuration'].on_page_load = function(wrapper) {
    const page = frappe.ui.make_app_page({parent: wrapper, title: __('Recovery Configuration'), single_column: true});
    const root = $('<div>').addClass('pr-ui-surface').appendTo(page.main);
    let selected = null;
    let active = true;
    $(wrapper).on('hide', () => {active = false;}).on('show', () => {active = true;});
    const open = () => {
        if (!selected || !active) return;
        if (selected.is_default) frappe.set_route('Form', 'Payment Recovery Settings');
        else frappe.set_route('Form', 'Recovery Company Settings', selected.company);
    };
    const button = $('<button>').attr('type', 'button').addClass('btn btn-primary btn-sm')
        .text(__('Open Company Settings')).prop('disabled', true).appendTo(root).on('click', open);
    const initialize = $('<button>').attr('type', 'button').addClass('btn btn-primary btn-sm')
        .text(__('Configure Default Recovery Company')).hide().appendTo(root)
        .on('click', () => {if (active) frappe.set_route('Form', 'Payment Recovery Settings');});
    if (frappe.model.can_read("User")) {
        $("<button>").attr("type", "button").addClass("btn btn-default btn-sm")
            .text(__("Users")).appendTo(root)
            .on("click", () => frappe.set_route("List", "User"));
    }
    root.addClass("pr-links").css({display:"flex", alignItems:"center"});
    wrapper.pr_configuration_picker = window.payment_recovery_ui.companySelector({
        parent: $('<div>').prependTo(root),
        onMetadata: metadata => initialize.toggle(Boolean(metadata.can_initialize_default)),
        onChange: (row, rows) => {
            selected = row;
            button.prop('disabled', !row);
        }
    });
    wrapper.pr_configuration_reload = () => {
        selected = null;
        button.prop('disabled', true);
        initialize.hide();
        wrapper.pr_configuration_picker.reload();
    };
    $('<button>').attr('type', 'button').addClass('btn btn-default btn-sm')
        .text(__('Additional Company Configurations')).appendTo(root)
        .on('click', () => frappe.set_route('List', 'Recovery Company Settings'));
};

frappe.pages['recovery-configuration'].on_page_show = function(wrapper) {
    wrapper.pr_configuration_reload?.();
};
