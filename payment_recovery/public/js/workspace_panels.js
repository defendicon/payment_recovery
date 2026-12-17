window.payment_recovery_ui = window.payment_recovery_ui || {};
// Scoped styling for application-owned dialogs only.
window.payment_recovery_ui.makeDialog = function(options) {
    const dialog = new frappe.ui.Dialog(options);
    if (dialog.$wrapper) $(dialog.$wrapper).addClass("pr-ui-dialog");
    return dialog;
};

// Embedded panels carry the parent's immutable company and lifecycle capability.
// A hidden/replaced panel cannot submit a retained dialog or expose late data.
window.payment_recovery_ui.panelRequest = function(options, alive, request) {
    if (!alive()) {
        if (request.error) request.error({stale: true});
        return Promise.resolve({});
    }
    return frappe.call({...request,
        args: {...request.args, ...(options.company ? {company: options.company} : {})},
        callback(response) {
            if (alive()) request.callback?.(response);
            else request.error?.({stale: true});
        },
        error(error) { if (alive()) request.error?.(error); },
        always(...args) { if (alive()) request.always?.(...args); }
    });
};

window.payment_recovery_ui.panelDialog = function(options, alive, definition) {
    const action = definition.primary_action;
    const dialog = window.payment_recovery_ui.makeDialog({...definition,
        primary_action(...args) {
            if (!alive()) { dialog.hide(); return; }
            return action?.apply(this, args);
        }
    });
    const show = dialog.show.bind(dialog);
    dialog.show = (...args) => { if (alive()) return show(...args); };
    options.registerDialog?.(dialog);
    return dialog;
};

window.payment_recovery_ui.mountCompanyPage = function({wrapper, page, mount}) {
    const root = $('<div>').appendTo(page.main);
    const companyHost = $('<div>').appendTo(root);
    const body = $('<div>').appendTo(root);
    let active = true, epoch = 0;
    const dialogs = new Set();
    function clear() {
        ++epoch;
        dialogs.forEach(dialog => dialog.hide());
        dialogs.clear();
        body.empty();
        page.clear_actions();
        page.clear_inner_toolbar();
        page.clear_menu();
    }
    const picker = window.payment_recovery_ui.companySelector({parent: companyHost,
        onChange(row) {
            if (!active) return;
            clear();
            if (!row) { body.text(__('No permitted recovery company selected.')); return; }
            const revision = epoch;
            const scopedPage = Object.create(page);
            scopedPage.main = body;
            const controller = mount({page: scopedPage, company: row.company,
                isDefaultCompany: Boolean(row.is_default),
                isCurrent: () => active && revision === epoch,
                registerDialog: dialog => dialogs.add(dialog)});
            controller.reload();
        }
    });
    function reload() {
        active = true;
        clear();
        const company = frappe.route_options?.company;
        if (company) delete frappe.route_options.company;
        picker.reload(company);
    }
    $(wrapper).on('hide', () => {active = false; clear();});
    return {reload};
};


window.payment_recovery_ui.mountRecovery = function(options) {
    const page = options.page;
    const alive = () => !options.isCurrent || options.isCurrent();
    const makeDialog = definition => window.payment_recovery_ui.panelDialog(options, alive, definition);
    const panelCall = request => window.payment_recovery_ui.panelRequest(options, alive, request);
    const root = $("<div>").addClass("pr-dashboard pr-ui-surface").appendTo(page.main);
    const meta = $("<div>").addClass("pr-meta").appendTo(root);
    const toolbar = $("<div>").addClass("pr-toolbar").appendTo(root);

    const search = $("<input>", {
        type: "search",
        placeholder: __("Search customer..."),
        class: "form-control"
    }).appendTo(toolbar);

    const statusFilter = $("<select>")
        .addClass("form-control")
        .appendTo(toolbar);

    [
        ["All", "All Follow-ups"],
        ["Due Today", "Due Today"],
        ["Missed", "Missed Follow-ups"],
        ["Upcoming", "Upcoming"],
        ["Unscheduled", "Unscheduled"]
    ].forEach(([value, label]) => {
        $("<option>").val(value).text(label).appendTo(statusFilter);
    });

    const priorityFilter = $("<select>")
        .addClass("form-control")
        .appendTo(toolbar);

    ["All", "High", "Normal", "Critical"].forEach(value => {
        $("<option>")
            .val(value)
            .text(value === "All" ? "All Priorities" : value)
            .appendTo(priorityFilter);
    });

    const count = $("<div>")
        .addClass("pr-meta")
        .appendTo(root);


    let data, sequence = 0;
    const money = value => format_currency(Number(value || 0), data.currency);
    const date = value => value ? frappe.datetime.str_to_user(value) : "—";
    const quick = window.payment_recovery_ui.simpleRecovery({
        root, panelCall, openWhatsApp, money, date, reload: loadDashboard
    });

    function renderTable() {
        if (!data) return;
        const query = String(search.val() || "")
            .toLowerCase().trim();

        const status = statusFilter.val();
        const priority = priorityFilter.val();

        const rows = data.customers.filter(row => {

            const searchable = (
                row.customer_name + " " + row.customer
            ).toLowerCase();

            return searchable.includes(query)
                && (
                    status === "All"
                    || row.followup_status === status
                )
                && (
                    priority === "All"
                    || row.priority === priority
                );
        });

        const order = {
            "Missed": 0,
            "Due Today": 1,
            "Unscheduled": 2,
            "Upcoming": 3
        };

        rows.sort((a, b) =>
            order[a.followup_status] -
            order[b.followup_status]
            || Number(b.outstanding_balance) -
               Number(a.outstanding_balance)
        );

        count.text(
            rows.length + " of " +
            data.customers.length + " customers"
        );

        quick.render(rows, data);
    }

    function openWhatsApp(row) {

        panelCall({
            method: "payment_recovery.whatsapp.get_whatsapp_data",
            args: {
                recovery_account: row.name
            },
            freeze: true,
            freeze_message: __("Preparing WhatsApp reminder..."),

            callback: function(r) {

                const customer = r.message;

                if (!customer) return;

                const numbers = customer.mobile_numbers || [];

                const balance = Number(
                    customer.outstanding
                ).toLocaleString("en-PK", {
                    maximumFractionDigits: 2
                });

                const options = [
                    "Polite Reminder",
                    "Firm Reminder"
                ];

                if (customer.commitment) {
                    options.push("Payment Promise Reminder");
                }

                function generateMessage(tone) {

                    const signature =
                        "\n\nShukriya,\n" + customer.company;

                    const greeting =
                        "Assalam o Alaikum,\n\n";

                    if (tone === "Firm Reminder") {

                        return greeting +
                            "Apki taraf " + data.currency + " " + balance +
                            "/- outstanding hain. Kindly " +
                            "pending payment priority par " +
                            "arrange karein aur payment ka " +
                            "schedule confirm karein." +
                            signature;
                    }

                    if (
                        tone === "Payment Promise Reminder"
                        && customer.commitment
                    ) {

                        const promise = customer.commitment;

                        return greeting +
                            "Ap ne " + promise.promised_date +
                            " ko " + data.currency + " " +
                            Number(promise.promised_amount)
                                .toLocaleString("en-PK") +
                            "/- payment ka commitment kiya tha. " +
                            "Kindly payment ka current status " +
                            "confirm kar dein." +
                            signature;
                    }

                    return greeting +
                        "Apki taraf " + data.currency + " " + balance +
                        "/- outstanding balance hai. " +
                        "Kindly payment arrange kar dein " +
                        "aur expected payment date confirm " +
                        "kar dein." +
                        signature;
                }

                const dialog = makeDialog({
                    title: __("WhatsApp Payment Reminder"),
                    size: "large",

                    fields: [
                        {
                            fieldname: "customer_name",
                            label: __("Customer"),
                            fieldtype: "Data",
                            default: customer.customer_name,
                            read_only: 1
                        },
                        {
                            fieldname: "outstanding",
                            label: __("Live Outstanding"),
                            fieldtype: "Currency",
                            default: customer.outstanding,
                            read_only: 1
                        },
                        {
                            fieldname: "mobile",
                            label: __("Mobile Number"),
                            fieldtype: "Data",
                            default: numbers[0] || "",
                            reqd: 1,
                            description:
                                "Verify the WhatsApp number before sending."
                        },
                        {
                            fieldname: "saved_mobile",
                            label: __("Saved Mobile Numbers"),
                            fieldtype: "Select",
                            options: [""]
                                .concat(numbers).join("\n"),

                            onchange: function() {

                                const selected =
                                    dialog.get_value("saved_mobile");

                                if (selected) {
                                    dialog.set_value(
                                        "mobile", selected
                                    );
                                }
                            }
                        },
                        {
                            fieldname: "reminder_type",
                            label: __("Reminder Type"),
                            fieldtype: "Select",
                            options: options.join("\n"),
                            default: options[0],

                            onchange: function() {

                                dialog.set_value(
                                    "message",
                                    generateMessage(
                                        dialog.get_value("reminder_type")
                                    )
                                );
                            }
                        },
                        {
                            fieldname: "message",
                            label: __("WhatsApp Message"),
                            fieldtype: "Small Text",
                            default: generateMessage(options[0]),
                            reqd: 1
                        }
                    ],

                    primary_action_label: __("Open WhatsApp"),

                    primary_action(values) {

                        let mobile = String(
                            values.mobile || ""
                        ).replace(/\D/g, "");

                        if (mobile.startsWith("0092")) {
                            mobile = mobile.slice(2);
                        }

                        if (
                            mobile.startsWith("03")
                            && mobile.length === 11
                        ) {
                            mobile = "92" + mobile.slice(1);
                        }

                        if (!/^923[0-9]{9}$/.test(mobile)) {

                            frappe.msgprint(
                                "Enter a valid Pakistani mobile number."
                            );

                            return;
                        }

                        const message = String(
                            values.message || ""
                        ).trim();

                        if (!message) return;

                        const url =
                            "https://wa.me/" + mobile +
                            "?text=" + encodeURIComponent(message);

                        window.open(
                            url,
                            "_blank",
                            "noopener,noreferrer"
                        );

                        dialog.hide();

                        frappe.show_alert({
                            message: __(
                                "WhatsApp opened. Confirm and send manually."
                            ),
                            indicator: "blue"
                        });
                    }
                });

                dialog.show();
            }
        });
    }



    function loadDashboard() {
        const request = ++sequence;
        panelCall({
            method: "payment_recovery.dashboard.get_dashboard",
            freeze: true,
            callback(response) {
                if (request !== sequence || !response.message) return;
                data = response.message;
                meta.text(data.company + " · " + __("Last sync") + " " + (data.last_sync || __("Never")));
                page.clear_primary_action();

                if (data.can_sync) {

                    page.set_primary_action(
                        __("Refresh Balances"),
                        function() {

                            frappe.confirm(
                                "Refresh recovery balances from Payment Ledger?",
                                function() {

                                    panelCall({
                                        method: "payment_recovery.dashboard.refresh_balances",
                                        type: "POST",
                                        freeze: true,
                                        freeze_message: __("Synchronizing balances..."),
                                        callback: function(r) {

                                            const result = r.message;

                                            frappe.show_alert({
                                                message:
                                                    "Balance sync completed. " +
                                                    "Recovery balances synchronized.",
                                                indicator: "green"
                                            });

                                            loadDashboard();
                                        }
                                    });
                                }
                            );
                        },
                        "refresh"
                    );
                }

                quick.invalidate();
                renderTable();
            }
        });
    }

    window.payment_recovery_ui.recordSearch(search);
    window.payment_recovery_ui.liveSearch(search, renderTable, {delay: 120});
    statusFilter.on("change", renderTable);
    priorityFilter.on("change", renderTable);
    page.set_secondary_action(__("Reload"), loadDashboard);
    return {reload: loadDashboard};
};
