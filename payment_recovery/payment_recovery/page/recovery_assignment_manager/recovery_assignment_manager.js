frappe.pages["recovery-assignment-manager"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Recovery Assignment Manager"),
        single_column: true
    });

    const controller = window.payment_recovery_ui.mountCompanyPage({wrapper, page, mount: mountRecoveryAssignment});
    wrapper.recovery_assignment_reload = controller.reload;
};

function mountRecoveryAssignment(options) {
    const page = options.page;
    const alive = options.isCurrent;
    const panelCall = request => window.payment_recovery_ui.panelRequest(options, alive, request);
    const makeDialog = definition => window.payment_recovery_ui.panelDialog(options, alive, definition);
    const route = (...args) => {
        if (!alive()) return;
        frappe.route_options = {...frappe.route_options, company: options.company};
        return frappe.set_route(...args);
    };

    const root = $("<div>")
        .addClass("pr-assignment pr-ui-surface")
        .css("padding", "16px 0")
        .appendTo(page.main);

    let data = null;
    let selected = new Set();
    let busy = false;

    const summary = $("<div>")
        .css({
            display: "grid",
            gridTemplateColumns:
                "repeat(auto-fit, minmax(180px, 1fr))",
            gap: "12px",
            marginBottom: "20px"
        })
        .appendTo(root);

    const controls = $("<div>")
        .addClass("row")
        .appendTo(root);

    function field(label, type, width) {

        const col = $("<div>")
            .addClass("col-md-" + width)
            .css("margin-bottom", "12px")
            .appendTo(controls);

        $("<label>")
            .text(__(label))
            .appendTo(col);

        return $("<" + type + ">")
            .addClass("form-control")
            .appendTo(col);
    }

    const search = field(
        "Search Customer", "input", 4
    ).attr("placeholder", __("Customer name or ID"));

    const filter = field(
        "Assignment Status", "select", 4
    );

    const officer = field(
        "Assign To", "select", 4
    );

    const reason = $("<textarea>")
        .addClass("form-control")
        .attr({
            rows: 3,
            maxlength: 1000,
            placeholder: __(
                "Enter assignment or reassignment reason"
            )
        })
        .css("margin-bottom", "12px")
        .appendTo(root);

    const toolbar = $("<div>")
        .css({
            display: "flex",
            gap: "12px",
            alignItems: "center",
            flexWrap: "wrap",
            marginBottom: "16px"
        })
        .appendTo(root);

    const selectionInfo = $("<strong>")
        .appendTo(toolbar);

    const previewButton = $("<button>")
        .addClass("btn btn-primary btn-sm")
        .text(__("Preview Assignment"))
        .appendTo(toolbar);

    $("<button>")
        .addClass("btn btn-default btn-sm")
        .text(__("Clear Selection"))
        .on("click", function() {
            if (busy) return;
            selected.clear();
            render();
        })
        .appendTo(toolbar);

    const tableBox = $("<div>")
        .addClass("table-responsive")
        .appendTo(root);

    function money(value) {
        return format_currency(
            Number(value || 0),
            data.currency
        );
    }

    function officerName(user) {

        if (!user) return __("Unassigned");

        const match = data.officers.find(
            row => row.name === user
        );

        return match
            ? match.full_name || match.name
            : user;
    }

    function card(label, value) {

        const box = $("<div>")
            .addClass("pr-ui-metric")
            .css({
                border: "1px solid var(--border-color)",
                borderRadius: "10px",
                padding: "16px",
                background: "var(--card-bg)"
            })
            .appendTo(summary);

        $("<div>")
            .addClass("text-muted")
            .text(__(label))
            .appendTo(box);

        $("<div>")
            .css({
                fontSize: "23px",
                fontWeight: "600",
                marginTop: "6px"
            })
            .text(value)
            .appendTo(box);
    }

    function getVisibleRows() {

        if (!data) return [];

        const term = String(
            search.val() || ""
        ).trim().toLowerCase();

        const status = filter.val();

        return data.accounts.filter(row => {

            const matches =
                !term ||
                String(row.customer_name || "")
                    .toLowerCase().includes(term) ||
                String(row.customer || "")
                    .toLowerCase().includes(term);

            if (!matches) return false;

            if (status === "unassigned") {
                return !row.assigned_user;
            }

            if (status === "assigned") {
                return Boolean(row.assigned_user);
            }

            if (status && status.startsWith("user:")) {
                return row.assigned_user === status.slice(5);
            }

            return true;
        });
    }

    function updateSelection() {

        const rows = data.accounts.filter(
            row => selected.has(row.name)
        );

        const balance = rows.reduce(
            (sum, row) =>
                sum + Number(row.outstanding_balance || 0),
            0
        );

        selectionInfo.text(
            rows.length + __(" selected | ") + money(balance)
        );

        previewButton.prop(
            "disabled",
            busy ||
            !rows.length ||
            !officer.val() ||
            !String(reason.val() || "").trim()
        );
    }

    function render() {

        if (!data) return;

        summary.empty();

        card(
            "Total Customers",
            data.accounts.length
        );

        card(
            "Assigned Customers",
            data.accounts.filter(
                row => row.assigned_user
            ).length
        );

        card(
            "Unassigned Customers",
            data.accounts.filter(
                row => !row.assigned_user
            ).length
        );

        card(
            "Unassigned Balance",
            money(
                data.accounts
                    .filter(row => !row.assigned_user)
                    .reduce(
                        (sum, row) =>
                            sum + Number(
                                row.outstanding_balance || 0
                            ),
                        0
                    )
            )
        );

        const rows = getVisibleRows();

        tableBox.empty();

        const table = $("<table>")
            .addClass("table table-bordered table-hover")
            .appendTo(tableBox);

        const head = $("<tr>")
            .appendTo($("<thead>").appendTo(table));

        const selectAll = $("<input>")
            .attr("type", "checkbox")
            .prop(
                "checked",
                rows.length > 0 &&
                rows.every(row => selected.has(row.name))
            )
            .appendTo($("<th>").appendTo(head));

        selectAll.on("change", function() {

            if (busy) return;

            const checked = $(this).is(":checked");

            rows.forEach(row => {

                if (checked) {
                    selected.add(row.name);
                } else {
                    selected.delete(row.name);
                }
            });

            render();
        });

        [
            "Customer",
            "Outstanding",
            "Priority",
            "Assigned Officer",
            "Status"
        ].forEach(label => {
            $("<th>").text(__(label)).appendTo(head);
        });

        const body = $("<tbody>").appendTo(table);

        rows.forEach(row => {

            const tr = $("<tr>").appendTo(body);

            $("<input>")
                .attr("type", "checkbox")
                .prop("checked", selected.has(row.name))
                .on("change", function() {

                    if (busy) return;

                    if ($(this).is(":checked")) {
                        selected.add(row.name);
                    } else {
                        selected.delete(row.name);
                    }

                    updateSelection();

                    selectAll.prop(
                        "checked",
                        rows.length > 0 &&
                        rows.every(
                            item => selected.has(item.name)
                        )
                    );
                })
                .appendTo($("<td>").appendTo(tr));

            const customerCell = $("<td>").appendTo(tr);

            $("<a>")
                .attr("href", "#")
                .text(row.customer_name || row.customer)
                .on("click", function(event) {

                    event.preventDefault();

                    route(
                        "Form",
                        "Customer Recovery Account",
                        row.name
                    );
                })
                .appendTo(customerCell);

            $("<td>")
                .text(money(row.outstanding_balance))
                .appendTo(tr);

            $("<td>")
                .text(row.priority || "")
                .appendTo(tr);

            $("<td>")
                .text(officerName(row.assigned_user))
                .appendTo(tr);

            $("<td>")
                .text(row.recovery_status || "")
                .appendTo(tr);
        });

        if (!rows.length) {

            $("<td>")
                .attr("colspan", 6)
                .addClass("text-muted")
                .text(__("No matching customers found"))
                .appendTo($("<tr>").appendTo(body));
        }

        updateSelection();
    }

    function setBusy(value) {

        busy = value;

        root.find(
            "input, select, textarea, button"
        ).prop("disabled", value);

        if (data) updateSelection();
    }

    function showPreview(result, args) {

        if (
            !result.versions ||
            Object.keys(result.versions).length
                !== result.selected
        ) {

            frappe.msgprint(__(
                "Invalid assignment preview. Please refresh."
            ));

            return;
        }

        const dialog = makeDialog({
            title: __("Confirm Customer Assignment"),
            size: "large",

            fields: [
                {
                    fieldname: "preview",
                    fieldtype: "HTML"
                }
            ],

            primary_action_label: __("Confirm Assignment"),

            primary_action() {

                if (busy) return;

                setBusy(true);

                dialog.get_primary_btn()
                    .prop("disabled", true);

                panelCall({
                    method:
                        "payment_recovery.assignment.assign_customers",
                    type: "POST",

                    args: {
                        ...args,
                        expected_versions: JSON.stringify(
                            result.versions
                        ),
                        dry_run: 0
                    },

                    freeze: true,
                    freeze_message: __(
                        "Saving customer assignments..."
                    ),

                    callback(response) {

                        if (!response.message) return;

                        dialog.hide();

                        frappe.show_alert({
                            message: __(
                                "{0} customer assignments saved.",
                                [response.message.assignments]
                            ),
                            indicator: "green"
                        });

                        selected.clear();
                        reason.val("");

                        loadData();
                    },

                    always() {

                        setBusy(false);

                        dialog.get_primary_btn()
                            .prop("disabled", false);
                    }
                });
            }
        });

        const content =
            dialog.fields_dict.preview.$wrapper;

        content.empty();

        $("<p>")
            .text(
                __("Assign to: ") +
                officerName(args.new_officer)
            )
            .appendTo(content);

        $("<p>")
            .text(
                __("Assignments: ") +
                result.assignments +
                __(" | Unchanged: ") +
                result.unchanged
            )
            .appendTo(content);

        $("<p>")
            .text(__("Reason: ") + args.reason)
            .appendTo(content);

        const table = $("<table>")
            .addClass("table table-bordered")
            .appendTo(content);

        const head = $("<tr>")
            .appendTo($("<thead>").appendTo(table));

        [
            "Customer",
            "Previous Officer",
            "New Officer",
            "Commitments",
            "Action"
        ].forEach(label => {

            $("<th>")
                .text(__(label))
                .appendTo(head);
        });

        const body = $("<tbody>").appendTo(table);

        result.details.forEach(row => {

            const tr = $("<tr>").appendTo(body);

            [
                row.customer_name,
                officerName(row.previous_officer),
                officerName(row.new_officer),
                row.commitments.length,
                row.action
            ].forEach(value => {

                $("<td>")
                    .text(String(value ?? ""))
                    .appendTo(tr);
            });
        });

        $("<p>")
            .addClass("text-muted")
            .text(__(
                "The server revalidates permissions, customer eligibility and record versions before saving."
            ))
            .appendTo(content);

        dialog.show();

        if (!result.assignments) {

            dialog.get_primary_btn()
                .prop("disabled", true);
        }
    }

    previewButton.on("click", function() {

        if (busy) return;

        const args = {
            recovery_accounts: JSON.stringify(
                Array.from(selected)
            ),
            new_officer: officer.val(),
            reason: String(
                reason.val() || ""
            ).trim()
        };

        if (!selected.size || !args.new_officer ||
            !args.reason) {

            frappe.msgprint(__(
                "Select customers, an officer and an assignment reason."
            ));

            return;
        }

        if (selected.size > 100) {

            frappe.msgprint(__(
                "A maximum of 100 customers can be assigned in one operation."
            ));

            return;
        }

        setBusy(true);

        panelCall({
            method:
                "payment_recovery.assignment.assign_customers",
            type: "POST",

            args: {
                ...args,
                dry_run: 1
            },

            freeze: true,

            callback(response) {

                if (response.message) {
                    showPreview(response.message, args);
                }
            },

            always() {
                setBusy(false);
            }
        });
    });

    function loadData() {

        const previousFilter = filter.val();
        const previousOfficer = officer.val();

        setBusy(true);

        panelCall({
            method:
                "payment_recovery.assignment.get_assignment_data",

            freeze: true,
            freeze_message: __(
                "Loading recovery assignments..."
            ),

            callback(response) {

                if (!response.message) return;

                data = response.message;

                const validNames = new Set(
                    data.accounts.map(row => row.name)
                );

                selected = new Set(
                    Array.from(selected).filter(
                        name => validNames.has(name)
                    )
                );

                filter.empty();
                officer.empty();

                [
                    ["all", "All Customers"],
                    ["assigned", "Assigned"],
                    ["unassigned", "Unassigned"]
                ].forEach(item => {

                    $("<option>")
                        .val(item[0])
                        .text(__(item[1]))
                        .appendTo(filter);
                });

                $("<option>")
                    .val("")
                    .text(__("Select Recovery Officer"))
                    .appendTo(officer);

                data.officers.forEach(row => {

                    const name =
                        row.full_name || row.name;

                    $("<option>")
                        .val(row.name)
                        .text(name)
                        .appendTo(officer);

                    $("<option>")
                        .val("user:" + row.name)
                        .text(name)
                        .appendTo(filter);
                });

                filter.val(previousFilter || "all");

                if (!filter.val()) filter.val("all");

                officer.val(previousOfficer || "");

                render();
            },

            always() {
                setBusy(false);
            }
        });
    }

    window.payment_recovery_ui.recordSearch(search);
    window.payment_recovery_ui.liveSearch(search, render, {delay: 120});
    filter.on("change", render);
    officer.on("change", updateSelection);
    reason.on("input", updateSelection);

    page.set_primary_action(
        __("Refresh"),
        function() {

            if (!busy) loadData();
        },
        "refresh"
    );

    page.add_inner_button(
        __("Assignment History"),
        function() {
            route(
                "List",
                "Recovery Assignment Log"
            );
        }
    );

    page.add_inner_button(
        __("Command Center"),
        function() {
            route(
                "payment-recovery-center"
            );
        }
    );

    return {reload: loadData};
}

frappe.pages["recovery-assignment-manager"].on_page_show = function(wrapper) {

    if (wrapper.recovery_assignment_reload) {
        wrapper.recovery_assignment_reload();
    }
};
