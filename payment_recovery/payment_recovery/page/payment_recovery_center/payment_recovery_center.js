frappe.pages["payment-recovery-center"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Payment Recovery Center"),
        single_column: true
    });

    const root = $("<div>")
        .addClass("pr-dashboard")
        .appendTo(page.main);

    $("<style>").text(`
        .pr-dashboard {padding: 16px 0;}
        .pr-meta {color: var(--text-muted); margin-bottom: 16px;}
        .pr-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit,minmax(180px,1fr));
            gap: 14px;
            margin-bottom: 22px;
        }
        .pr-card {
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 18px;
            cursor: pointer;
        }
        .pr-label {
            color: var(--text-muted);
            font-size: 12px;
            margin-bottom: 8px;
        }
        .pr-value {font-size: 24px; font-weight: 700;}
        .pr-toolbar {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin: 18px 0;
        }
        .pr-toolbar input {max-width: 320px;}
        .pr-toolbar select {max-width: 190px;}
        .pr-table-wrap {
            overflow-x: auto;
            border: 1px solid var(--border-color);
            border-radius: 10px;
        }
        .pr-table {
            margin-bottom: 0;
            min-width: 1000px;
        }
        .pr-table th {
            white-space: nowrap;
            font-size: 12px;
            color: var(--text-muted);
            padding: 14px 10px;
        }
        .pr-table td {
            vertical-align: middle;
            padding: 14px 10px;
        }
        .pr-money {white-space: nowrap; font-weight: 600;}
        .pr-high {color: #dc563e; font-weight: 600;}
        .pr-missed {color: #dc563e;}
        .pr-due {color: #c28b21;}
        .pr-actions {display: flex; gap: 6px;}
        .pr-empty {padding: 32px; text-align: center;}
        .pr-links {display: flex; gap: 8px; flex-wrap: wrap;}
    `).appendTo(root);

    const meta = $("<div>").addClass("pr-meta").appendTo(root);
    const cards = $("<div>").addClass("pr-grid").appendTo(root);
    const links = $("<div>").addClass("pr-links").appendTo(root);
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

    const tableWrap = $("<div>")
        .addClass("pr-table-wrap")
        .appendTo(root);

    let data = null;

    function money(value) {
        return format_currency(
            Number(value || 0),
            data.currency
        );
    }

    function date(value) {
        return value
            ? frappe.datetime.str_to_user(value)
            : "—";
    }

    function button(parent, label, callback) {
        return $("<button>", {
            type: "button",
            class: "btn btn-default btn-sm"
        }).text(label).on("click", callback).appendTo(parent);
    }

    function shortcut(label, doctype) {
        button(links, label, () => {
            frappe.set_route("List", doctype);
        });
    }

    shortcut("Recovery Accounts", "Customer Recovery Account");
    shortcut("Payment Commitments", "Customer Payment Commitment");
    shortcut("Follow-up History", "Payment Recovery Follow-up");

    const settingsButton = button(
        links,
        "Recovery Settings",
        () => {
            frappe.set_route(
                "Form", "Payment Recovery Settings"
            );
        }
    );

    settingsButton.hide();

    function card(label, value, callback, cssClass) {

        const item = $("<div>")
            .addClass("pr-card")
            .appendTo(cards);

        $("<div>")
            .addClass("pr-label")
            .text(label)
            .appendTo(item);

        $("<div>")
            .addClass("pr-value")
            .addClass(cssClass || "")
            .text(value)
            .appendTo(item);

        if (callback) {
            item.on("click", callback);
        }
    }

    function filter(status, priority) {
        statusFilter.val(status || "All");
        priorityFilter.val(priority || "All");
        renderTable();
    }

    function renderCards() {

        cards.empty();

        const s = data.summary;

        card(
            "Total Outstanding",
            money(s.total_outstanding),
            () => filter("All", "All")
        );

        card(
            "Recovery Customers",
            s.active_customers,
            () => filter("All", "All")
        );

        card(
            "Due Today",
            s.due_today,
            () => filter("Due Today", "All"),
            "pr-due"
        );

        card(
            "Missed Follow-ups",
            s.missed_followups,
            () => filter("Missed", "All"),
            "pr-missed"
        );

        card(
            "High Priority",
            s.high_priority,
            () => filter("All", "High"),
            "pr-high"
        );

        card(
            "Upcoming",
            s.upcoming,
            () => filter("Upcoming", "All")
        );
    }

    function renderTable() {

        if (!data) return;

        tableWrap.empty();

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

        if (!rows.length) {

            $("<div>")
                .addClass("pr-empty")
                .text("No matching recovery customers.")
                .appendTo(tableWrap);

            return;
        }

        const table = $("<table>")
            .addClass("table table-hover pr-table")
            .appendTo(tableWrap);

        const head = $("<tr>")
            .appendTo($("<thead>").appendTo(table));

        [
            "#", "Customer", "Outstanding",
            "Last Payment", "Payment Amount",
            "Next Follow-up", "Status",
            "Priority", "Actions"
        ].forEach(label => {
            $("<th>").text(label).appendTo(head);
        });

        const body = $("<tbody>").appendTo(table);

        rows.forEach((row, index) => {

            const tr = $("<tr>").appendTo(body);

            function cell(value, cssClass) {
                return $("<td>")
                    .addClass(cssClass || "")
                    .text(value)
                    .appendTo(tr);
            }

            cell(index + 1);
            cell(row.customer_name);
            cell(money(row.outstanding_balance), "pr-money");
            cell(date(row.last_payment_date));
            cell(money(row.last_payment_amount));
            cell(date(row.next_followup_date));

            cell(
                row.followup_status,
                row.followup_status === "Missed"
                    ? "pr-missed"
                    : row.followup_status === "Due Today"
                        ? "pr-due"
                        : ""
            );

            cell(
                row.priority,
                row.priority === "High"
                    ? "pr-high"
                    : ""
            );

            const actions = $("<div>")
                .addClass("pr-actions")
                .appendTo($("<td>").appendTo(tr));

            button(actions, "Open", () => {
                frappe.set_route(
                    "Form",
                    "Customer Recovery Account",
                    row.name
                );
            });

            if (data.can_whatsapp) {
                button(actions, "WhatsApp", () => {
                    openWhatsApp(row);
                });
            }

            if (data.can_create_followup) {
                button(actions, "Follow-up", () => {
                    openFollowup(row);
                });
            }
        });
    }


    function openFollowup(row) {

        const dialog = new frappe.ui.Dialog({
            title: __("Record Payment Follow-up"),
            size: "large",
            fields: [
                {
                    fieldname: "customer_name",
                    label: __("Customer"),
                    fieldtype: "Data",
                    default: row.customer_name,
                    read_only: 1
                },
                {
                    fieldname: "outstanding",
                    label: __("Outstanding Balance"),
                    fieldtype: "Currency",
                    default: row.outstanding_balance,
                    read_only: 1
                },
                {
                    fieldname: "contact_method",
                    label: __("Contact Method"),
                    fieldtype: "Select",
                    options: [
                        "Phone Call",
                        "WhatsApp",
                        "Visit",
                        "SMS",
                        "Other"
                    ].join("\n"),
                    default: "Phone Call",
                    reqd: 1
                },
                {
                    fieldname: "outcome",
                    label: __("Customer Response"),
                    fieldtype: "Select",
                    options: [
                        "Promise to Pay",
                        "No Response",
                        "Call Again Later",
                        "Payment Refused",
                        "Payment Dispute",
                        "Payment Received",
                        "Other"
                    ].filter(
                        value => data.can_create_commitment
                            || value !== "Promise to Pay"
                    ).join("\n"),
                    default: data.can_create_commitment
                        ? "Promise to Pay" : "No Response",
                    reqd: 1
                },
                {
                    fieldname: "promised_amount",
                    label: __("Promised Payment Amount"),
                    fieldtype: "Currency",
                    depends_on:
                        "eval:doc.outcome=='Promise to Pay'"
                },
                {
                    fieldname: "promised_date",
                    label: __("Promised Payment Date"),
                    fieldtype: "Date",
                    default: frappe.datetime.add_days(
                        frappe.datetime.get_today(), 1
                    ),
                    depends_on:
                        "eval:doc.outcome=='Promise to Pay'",
                    onchange: function() {
                        const due = dialog.get_value(
                            "promised_date"
                        );
                        if (due) {
                            dialog.set_value(
                                "next_followup_date", due
                            );
                        }
                    }
                },
                {
                    fieldname: "next_followup_date",
                    label: __("Next Follow-up Date"),
                    fieldtype: "Date",
                    default: frappe.datetime.add_days(
                        frappe.datetime.get_today(), 1
                    ),
                    reqd: 1
                },
                {
                    fieldname: "remarks",
                    label: __("Conversation Remarks"),
                    fieldtype: "Small Text",
                    reqd: 1
                }
            ],
            primary_action_label: __("Save Follow-up"),

            primary_action(values) {

                frappe.call({
                    method: "payment_recovery.followup.record_followup",
                    type: "POST",
                    btn: dialog.get_primary_btn(),
                    freeze: true,
                    freeze_message: __("Saving follow-up..."),

                    args: {
                        recovery_account: row.name,
                        contact_method: values.contact_method,
                        outcome: values.outcome,
                        next_followup_date:
                            values.next_followup_date,
                        remarks: values.remarks,
                        promised_amount:
                            values.promised_amount || 0,
                        promised_date:
                            values.promised_date || null
                    },

                    callback: function(r) {

                        if (!r.message) return;

                        dialog.hide();

                        frappe.show_alert({
                            message: __("Follow-up saved successfully"),
                            indicator: "green"
                        });

                        loadDashboard();
                    }
                });
            }
        });

        dialog.show();
    }



    function openWhatsApp(row) {

        frappe.call({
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
                            "Apki taraf Rs. " + balance +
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
                            " ko Rs. " +
                            Number(promise.promised_amount)
                                .toLocaleString("en-PK") +
                            "/- payment ka commitment kiya tha. " +
                            "Kindly payment ka current status " +
                            "confirm kar dein." +
                            signature;
                    }

                    return greeting +
                        "Apki taraf Rs. " + balance +
                        "/- outstanding balance hai. " +
                        "Kindly payment arrange kar dein " +
                        "aur expected payment date confirm " +
                        "kar dein." +
                        signature;
                }

                const dialog = new frappe.ui.Dialog({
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

        frappe.call({
            method: "payment_recovery.dashboard.get_dashboard",
            freeze: true,
            freeze_message: __("Loading Recovery Center..."),
            callback: function(response) {

                data = response.message;

                if (!data) return;

                settingsButton.toggle(
                    Boolean(data.can_manage_settings)
                );

                meta.text(
                    data.company +
                    " | Last synchronized: " +
                    (data.last_sync || "Never")
                );

                page.clear_primary_action();

                if (data.can_sync) {

                    page.set_primary_action(
                        __("Refresh Balances"),
                        function() {

                            frappe.confirm(
                                "Refresh recovery balances from Payment Ledger?",
                                function() {

                                    frappe.call({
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

                renderCards();
                renderTable();
            }
        });
    }

    search.on("input", renderTable);
    statusFilter.on("change", renderTable);
    priorityFilter.on("change", renderTable);

    page.set_secondary_action(
        __("Reload Dashboard"),
        loadDashboard
    );


    // PHASE 4F ADVANCED RECOVERY NAVIGATION

    page.add_menu_item(
        __("Advanced Recovery Center"),
        () => frappe.set_route(
            "advanced-recovery-center"
        )
    );

    $("<button>")
        .attr("type", "button")
        .addClass("btn btn-primary btn-sm")
        .text(__("Advanced Recovery"))
        .on("click", function() {
            frappe.set_route(
                "advanced-recovery-center"
            );
        })
        .insertBefore(cards)
        .css("margin-bottom", "12px");

    wrapper.pr_reload = loadDashboard;
};

frappe.pages["payment-recovery-center"].on_page_show = function(wrapper) {
    if (wrapper.pr_reload) {
        wrapper.pr_reload();
    }
};
