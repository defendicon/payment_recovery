frappe.pages["credit-management-center"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Credit Management Center"),
        single_column: true
    });

    const API = "payment_recovery.credit.api.";

    const root = $("<div>")
        .addClass("pr-credit-center")
        .css("padding", "16px 0")
        .appendTo(page.main);

    let data = null;
    let busy = false;
    let currentTab = "Customers";

    const subtitle = $("<div>")
        .addClass("text-muted")
        .css("margin-bottom", "12px")
        .appendTo(root);

    const notice = $("<div>")
        .addClass("alert alert-info")
        .text(__(
            "Monitoring mode: approved policies and credit holds do not automatically block sales transactions."
        ))
        .appendTo(root);

    const summary = $("<div>")
        .css({
            display: "grid",
            gridTemplateColumns:
                "repeat(auto-fit, minmax(195px, 1fr))",
            gap: "12px",
            marginBottom: "22px"
        })
        .appendTo(root);

    const tabs = $("<div>")
        .css({
            display: "flex",
            gap: "8px",
            flexWrap: "wrap",
            marginBottom: "18px"
        })
        .appendTo(root);

    const controls = $("<div>")
        .addClass("row")
        .appendTo(root);

    const content = $("<div>")
        .appendTo(root);

    function money(value) {

        if (value === null || value === undefined) {
            return __("Not Configured");
        }

        return format_currency(
            Number(value),
            data ? data.currency : undefined
        );
    }

    function valueOrDash(value) {

        return (
            value === null ||
            value === undefined ||
            value === ""
        ) ? "—" : String(value);
    }

    function rpc(method, args, type, callback, done) {

        frappe.call({
            method: API + method,
            args: args || {},
            type: type || "GET",
            freeze: true,
            freeze_message: __("Processing credit information..."),

            callback(response) {

                if (!response.exc && response.message) {

                    callback(response.message);
                }
            },

            always() {

                if (done) done();
            }
        });
    }

    function button(parent, label, callback, primary=false) {

        return $("<button>")
            .attr("type", "button")
            .addClass(
                primary
                    ? "btn btn-primary btn-sm"
                    : "btn btn-default btn-sm"
            )
            .text(__(label))
            .on("click", callback)
            .appendTo(parent);
    }

    function badge(parent, status) {

        const colors = {
            "Within Limit": "green",
            "Near Limit": "orange",
            "Limit Reached": "orange",
            "Over Limit": "red",
            "On Hold": "red",
            "Not Configured": "gray",
            "Disabled": "gray",
            "Excluded": "gray",
            "Approved": "green",
            "Rejected": "red",
            "Pending": "orange"
        };

        return $("<span>")
            .addClass(
                "indicator-pill " +
                (colors[status] || "gray")
            )
            .text(__(status || "Unknown"))
            .appendTo(parent);
    }

    function metric(label, value) {

        const box = $("<div>")
            .css({
                border: "1px solid var(--border-color)",
                background: "var(--card-bg)",
                borderRadius: "12px",
                padding: "17px",
                minHeight: "92px"
            })
            .appendTo(summary);

        $("<div>")
            .addClass("text-muted")
            .css("font-size", "12px")
            .text(__(label))
            .appendTo(box);

        $("<div>")
            .css({
                fontSize: "21px",
                fontWeight: "600",
                marginTop: "8px"
            })
            .text(value)
            .appendTo(box);
    }

    function renderSummary() {

        summary.empty();

        const s = data.summary;

        metric("Commercial Credit Exposure",
            money(s.net_credit_exposure));

        metric("Financial Outstanding",
            money(s.financial_outstanding));

        metric("Unbilled Sales Orders",
            money(s.sales_order_exposure));

        metric("Unbilled Deliveries",
            money(s.delivery_exposure));

        metric("Commercial Customers",
            s.customers);

        metric("Approved Credit Policies",
            s.configured_policies);

        metric("Effective Approved Limits",
            money(s.effective_approved_limits));

        metric("Available Policy Credit",
            money(s.available_credit));

        metric("Unconfigured Policies",
            s.unconfigured_policies);

        metric("Over Limit",
            s.over_limit);

        metric("Credit Holds",
            s.on_hold);

        metric("Pending Approvals",
            s.pending_approvals);
    }

    function makeTable(parent, headings) {

        const box = $("<div>")
            .addClass("table-responsive")
            .appendTo(parent);

        const table = $("<table>")
            .addClass(
                "table table-bordered table-hover"
            )
            .appendTo(box);

        const tr = $("<tr>")
            .appendTo($("<thead>").appendTo(table));

        headings.forEach(label => {

            $("<th>")
                .css("white-space", "nowrap")
                .text(__(label))
                .appendTo(tr);
        });

        return $("<tbody>").appendTo(table);
    }

    function cell(tr, value) {

        return $("<td>")
            .text(valueOrDash(value))
            .appendTo(tr);
    }

    function empty(parent, message) {

        $("<div>")
            .addClass("text-muted")
            .css({
                textAlign: "center",
                padding: "36px 12px"
            })
            .text(__(message))
            .appendTo(parent);
    }

    function renderTabs() {

        tabs.empty();

        [
            ["Customers", "Customer Credit Profiles"],
            ["Approvals", "Pending Approvals"],
            ["Holds", "Credit Holds"]
        ].forEach(item => {

            button(
                tabs,
                item[1],
                function() {
                    currentTab = item[0];
                    renderContent();
                },
                currentTab === item[0]
            );
        });
    }

    function renderCustomers(heldOnly=false) {

        controls.empty();
        content.empty();

        const searchBox = $("<div>")
            .addClass("col-md-6")
            .css("margin-bottom", "12px")
            .appendTo(controls);

        const search = $("<input>")
            .addClass("form-control")
            .attr(
                "placeholder",
                __("Search customer name or ID")
            )
            .appendTo(searchBox);

        const filterBox = $("<div>")
            .addClass("col-md-4")
            .css("margin-bottom", "12px")
            .appendTo(controls);

        const filter = $("<select>")
            .addClass("form-control")
            .appendTo(filterBox);

        [
            "All Statuses",
            "Not Configured",
            "Within Limit",
            "Near Limit",
            "Limit Reached",
            "Over Limit",
            "On Hold",
            "Disabled"
        ].forEach(status => {

            $("<option>")
                .val(status)
                .text(__(status))
                .appendTo(filter);
        });

        function draw() {

            content.empty();

            const term = String(
                search.val() || ""
            ).toLowerCase().trim();

            const status = filter.val();

            const rows = data.customers.filter(row => {

                if (heldOnly && !row.credit_hold) {
                    return false;
                }

                if (
                    status !== "All Statuses" &&
                    row.policy_status !== status
                ) {
                    return false;
                }

                return (
                    !term ||
                    String(row.customer_name)
                        .toLowerCase().includes(term) ||
                    String(row.customer)
                        .toLowerCase().includes(term)
                );
            });

            if (!rows.length) {

                empty(content, heldOnly
                    ? "No matching credit holds"
                    : "No matching customers"
                );

                return;
            }

            $("<p>")
                .addClass("text-muted")
                .text(
                    rows.length +
                    __(" customer profiles")
                )
                .appendTo(content);

            const body = makeTable(content, [
                "Customer",
                "Outstanding",
                "Pending Orders",
                "Credit Exposure",
                "Approved Limit",
                "Available Credit",
                "Utilization",
                "Policy Status",
                "Actions"
            ]);

            rows.forEach(row => {

                const tr = $("<tr>").appendTo(body);

                const customerCell = $("<td>")
                    .appendTo(tr);

                $("<a>")
                    .attr("href", "#")
                    .text(row.customer_name)
                    .on("click", function(event) {

                        event.preventDefault();

                        openProfile(row.customer);
                    })
                    .appendTo(customerCell);

                cell(tr, money(
                    row.financial_outstanding
                ));

                cell(tr, money(
                    row.sales_order_exposure
                ));

                cell(tr, money(
                    row.total_credit_exposure
                ));

                cell(tr, money(
                    row.effective_approved_limit
                ));

                cell(tr, money(
                    row.available_credit
                ));

                cell(tr,
                    row.credit_utilization === null
                        ? "—"
                        : row.credit_utilization + "%"
                );

                const statusCell = $("<td>")
                    .appendTo(tr);

                badge(
                    statusCell,
                    row.policy_status
                );

                if (row.hold_review_due) {

                    $("<div>")
                        .addClass("text-muted small")
                        .text(__("Review due"))
                        .appendTo(statusCell);
                }

                const actions = $("<td>")
                    .appendTo(tr);

                button(
                    actions,
                    "Profile",
                    () => openProfile(row.customer)
                );
            });
        }

        search.on("input", draw);
        filter.on("change", draw);

        draw();
    }

    function renderApprovals() {

        controls.empty();
        content.empty();

        const rows = data.pending_approvals;

        if (!rows.length) {

            empty(
                content,
                "No pending credit approvals"
            );

            return;
        }

        const body = makeTable(content, [
            "Customer",
            "Request Type",
            "Requested Policy",
            "Requested By",
            "Requested On",
            "Actions"
        ]);

        rows.forEach(row => {

            const tr = $("<tr>").appendTo(body);

            cell(tr, row.customer_name);

            cell(tr, row.request_type);

            let description = "";

            if (row.request_type === "Permanent") {

                description =
                    money(row.requested_limit) +
                    " / " +
                    row.requested_credit_days +
                    __(" days");

            } else if (
                row.request_type === "Temporary"
            ) {

                description =
                    "+" + money(row.additional_limit) +
                    " | " + row.valid_from +
                    " → " + row.valid_until;

            } else {

                description = row.requested_action;
            }

            cell(tr, description);

            cell(tr, row.requested_by);

            cell(tr, row.requested_on);

            const actions = $("<td>")
                .css("white-space", "nowrap")
                .appendTo(tr);

            button(
                actions,
                "Review",
                () => reviewRequest(row),
                Boolean(row.can_decide)
            );
        });
    }

    function renderContent() {

        if (!data) return;

        renderTabs();

        if (currentTab === "Approvals") {

            renderApprovals();

        } else {

            renderCustomers(
                currentTab === "Holds"
            );
        }
    }

    function detailLine(parent, label, value) {

        const row = $("<div>")
            .css({
                display: "flex",
                justifyContent: "space-between",
                gap: "12px",
                padding: "8px 0",
                borderBottom:
                    "1px solid var(--border-color)"
            })
            .appendTo(parent);

        $("<span>")
            .addClass("text-muted")
            .text(__(label))
            .appendTo(row);

        $("<strong>")
            .css("text-align", "right")
            .text(valueOrDash(value))
            .appendTo(row);
    }

    function section(parent, title) {

        $("<h5>")
            .css("margin", "22px 0 10px")
            .text(__(title))
            .appendTo(parent);
    }

    function openProfile(customer) {

        rpc(
            "get_customer_profile",
            {customer},
            "GET",
            showProfile
        );
    }

    function showProfile(profile) {

        const dialog = new frappe.ui.Dialog({
            title: profile.customer_name,
            size: "extra-large",
            fields: [
                {
                    fieldtype: "HTML",
                    fieldname: "profile"
                }
            ]
        });

        const parent =
            dialog.fields_dict.profile.$wrapper;

        const header = $("<div>")
            .css({
                display: "flex",
                gap: "10px",
                alignItems: "center"
            })
            .appendTo(parent);

        badge(header, profile.policy_status);

        $("<span>")
            .addClass("text-muted")
            .text(__("Monitoring Mode"))
            .appendTo(header);

        section(parent, "Financial Exposure");

        detailLine(
            parent,
            "Outstanding Receivables",
            money(profile.financial_outstanding)
        );

        detailLine(
            parent,
            "Unbilled Sales Orders",
            money(profile.sales_order_exposure)
        );

        detailLine(
            parent,
            "Unbilled Deliveries",
            money(profile.delivery_exposure)
        );

        detailLine(
            parent,
            "Total Credit Exposure",
            money(profile.total_credit_exposure)
        );

        section(parent, "Approved Credit Policy");

        detailLine(
            parent,
            "Native ERPNext Credit Limit",
            profile.native_erpnext_limit > 0
                ? money(profile.native_erpnext_limit)
                : __("Not Configured")
        );

        detailLine(
            parent,
            "Permanent Approved Limit",
            money(profile.permanent_approved_limit)
        );

        detailLine(
            parent,
            "Temporary Additional Limit",
            money(profile.temporary_additional_limit)
        );

        detailLine(
            parent,
            "Temporary Facility Expiry",
            profile.temporary_expiry
        );

        detailLine(
            parent,
            "Effective Approved Limit",
            money(profile.effective_approved_limit)
        );

        detailLine(
            parent,
            "Available Policy Credit",
            money(profile.policy_available_credit)
        );

        detailLine(
            parent,
            "Approved Credit Days",
            profile.approved_credit_days
        );

        detailLine(
            parent,
            "Credit Hold",
            profile.credit_hold
                ? __("On Hold")
                : __("Not Held")
        );

        detailLine(
            parent,
            "Hold Review Date",
            profile.hold_details.review_date
        );

        detailLine(
            parent,
            "Recovery Officer",
            profile.assigned_user
        );

        if (profile.credit_hold) {

            detailLine(
                parent,
                "Hold Reason",
                profile.hold_details.hold_reason
            );
        }

        if (profile.policy_warnings.length) {

            section(parent, "Policy Warnings");

            profile.policy_warnings.forEach(warning => {

                $("<div>")
                    .addClass("alert alert-warning")
                    .css("margin-bottom", "6px")
                    .text(warning)
                    .appendTo(parent);
            });
        }

        section(parent, "Pending Sales Orders");

        const details = profile.order_details;

        if (!details.accessible) {

            empty(
                parent,
                "Sales Order details are not accessible under your ERPNext permissions."
            );

        } else if (!details.orders.length) {

            empty(parent, "No visible pending orders");

        } else {

            const body = makeTable(parent, [
                "Order",
                "Order Date",
                "Delivery Date",
                "Unbilled Exposure",
                "Billed %",
                "Delivery Overdue"
            ]);

            details.orders.forEach(order => {

                const tr = $("<tr>")
                    .appendTo(body);

                const link = $("<td>")
                    .appendTo(tr);

                $("<a>")
                    .attr("href", "#")
                    .text(order.name)
                    .on("click", function(event) {

                        event.preventDefault();

                        dialog.hide();

                        frappe.set_route(
                            "Form",
                            "Sales Order",
                            order.name
                        );
                    })
                    .appendTo(link);

                cell(tr, order.transaction_date);

                cell(tr, order.delivery_date);

                cell(tr, money(
                    order.unbilled_exposure
                ));

                cell(tr,
                    Number(order.per_billed)
                        .toFixed(2) + "%"
                );

                cell(tr,
                    order.delivery_overdue_days +
                    __(" days")
                );
            });

            $("<p>")
                .addClass("text-muted")
                .text(__(
                    "Order details are filtered by your native Sales Order permissions."
                ))
                .appendTo(parent);
        }

        const actions = $("<div>")
            .css({
                display: "flex",
                gap: "8px",
                flexWrap: "wrap",
                marginTop: "22px"
            })
            .appendTo(parent);

        const eligible = (
            profile.classification === "Commercial" &&
            !profile.customer_disabled
        );

        if (data.capabilities.can_request) {

            if (eligible) {

                button(
                    actions,
                    "Request Permanent Limit",
                    function() {
                        dialog.hide();
                        requestPermanent(profile);
                    },
                    true
                );

                if (profile.permanent_approved_limit) {

                    button(
                        actions,
                        "Request Temporary Credit",
                        function() {
                            dialog.hide();
                            requestTemporary(profile);
                        }
                    );
                }
            }

            if (eligible || profile.credit_hold) {

                button(
                    actions,
                    profile.credit_hold
                        ? "Request Release"
                        : "Request Credit Hold",
                    function() {
                        dialog.hide();
                        requestHold(profile);
                    }
                );
            }
        }

        dialog.show();
    }

    function submitDialog(
        title,
        fields,
        method,
        buildArgs
    ) {

        const dialog = new frappe.ui.Dialog({
            title: __(title),
            fields,

            primary_action_label: __("Submit Request"),

            primary_action(values) {

                if (dialog.prBusy) return;

                dialog.prBusy = true;

                dialog.get_primary_btn()
                    .prop("disabled", true);

                rpc(
                    method,
                    buildArgs(values),
                    "POST",
                    function(result) {

                        dialog.hide();

                        frappe.show_alert({
                            message: __(
                                "Credit request submitted successfully."
                            ),
                            indicator: "green"
                        });

                        currentTab = "Approvals";

                        loadData();
                    },
                    function() {

                        dialog.prBusy = false;

                        dialog.get_primary_btn()
                            .prop("disabled", false);
                    }
                );
            }
        });

        dialog.show();
    }

    function reasonField() {

        return {
            fieldtype: "Small Text",
            fieldname: "reason",
            label: __("Business Justification"),
            reqd: 1
        };
    }

    function requestPermanent(profile) {

        submitDialog(
            "Permanent Credit Limit Request",
            [
                {
                    fieldtype: "Data",
                    fieldname: "customer_name",
                    label: __("Customer"),
                    default: profile.customer_name,
                    read_only: 1
                },
                {
                    fieldtype: "Currency",
                    fieldname: "requested_limit",
                    label: __("Requested Credit Limit"),
                    default:
                        profile.permanent_approved_limit
                        || undefined,
                    reqd: 1
                },
                {
                    fieldtype: "Int",
                    fieldname: "requested_credit_days",
                    label: __("Requested Credit Days"),
                    default:
                        profile.approved_credit_days
                        ?? 0,
                    reqd: 1
                },
                reasonField()
            ],
            "submit_permanent_request",
            values => ({
                customer: profile.customer,
                requested_limit:
                    values.requested_limit,
                requested_credit_days:
                    values.requested_credit_days,
                reason: values.reason
            })
        );
    }

    function requestTemporary(profile) {

        submitDialog(
            "Temporary Credit Request",
            [
                {
                    fieldtype: "Data",
                    fieldname: "customer_name",
                    label: __("Customer"),
                    default: profile.customer_name,
                    read_only: 1
                },
                {
                    fieldtype: "Currency",
                    fieldname: "additional_limit",
                    label: __("Additional Credit Amount"),
                    reqd: 1
                },
                {
                    fieldtype: "Date",
                    fieldname: "valid_from",
                    label: __("Valid From"),
                    default: frappe.datetime.get_today(),
                    reqd: 1
                },
                {
                    fieldtype: "Date",
                    fieldname: "valid_until",
                    label: __("Valid Until"),
                    reqd: 1
                },
                reasonField()
            ],
            "submit_temporary_request",
            values => ({
                customer: profile.customer,
                additional_limit:
                    values.additional_limit,
                valid_from: values.valid_from,
                valid_until: values.valid_until,
                reason: values.reason
            })
        );
    }

    function requestHold(profile) {

        const action = profile.credit_hold
            ? "Release" : "Hold";

        const reasons = action === "Hold"
            ? [
                "Overdue Payments",
                "Broken Payment Commitment",
                "Credit Limit Exceeded",
                "Payment Dispute",
                "Management Decision",
                "Other"
            ]
            : [
                "Payment Received",
                "Settlement Agreement",
                "Management Decision",
                "Other"
            ];

        const fields = [
            {
                fieldtype: "Data",
                fieldname: "customer_name",
                label: __("Customer"),
                default: profile.customer_name,
                read_only: 1
            },
            {
                fieldtype: "Select",
                fieldname: "category",
                label: __("Reason Category"),
                options: reasons.join("\n"),
                reqd: 1
            }
        ];

        if (action === "Hold") {

            fields.push({
                fieldtype: "Date",
                fieldname: "review_date",
                label: __("Review Date"),
                reqd: 1
            });
        }

        fields.push(reasonField());

        submitDialog(
            "Credit " + action + " Request",
            fields,
            "submit_hold_request",
            values => ({
                customer: profile.customer,
                action,
                category: values.category,
                reason: values.reason,
                review_date:
                    values.review_date || null
            })
        );
    }

    function reviewRequest(row) {

        // Fetch a fresh profile before displaying
        // the approval decision dialog.

        rpc(
            "get_customer_profile",
            {customer: row.customer},
            "GET",
            profile => showReview(row, profile)
        );
    }

    function showReview(row, profile) {

        const allowed = Boolean(
            row.can_decide &&
            data.capabilities.can_approve &&
            row.requested_by !== frappe.session.user
        );

        const fields = [
            {
                fieldtype: "HTML",
                fieldname: "details"
            }
        ];

        if (allowed) {

            fields.push(
                {
                    fieldtype: "Select",
                    fieldname: "decision",
                    label: __("Management Decision"),
                    options: "\nApproved\nRejected",
                    reqd: 1
                },
                {
                    fieldtype: "Small Text",
                    fieldname: "reason",
                    label: __("Decision Remarks"),
                    reqd: 1
                }
            );
        }

        const options = {
            title: __("Review Credit Request"),
            size: "large",
            fields
        };

        if (allowed) {

            options.primary_action_label =
                __("Confirm Decision");

            options.primary_action = function(values) {

                if (dialog.prBusy) return;

                dialog.prBusy = true;

                dialog.get_primary_btn()
                    .prop("disabled", true);

                rpc(
                    "decide_request",
                    {
                        request_type: row.request_type,
                        request: row.name,
                        decision: values.decision,
                        reason: values.reason
                    },
                    "POST",
                    function(result) {

                        dialog.hide();

                        frappe.show_alert({
                            message: __(
                                "Credit decision saved: {0}",
                                [result.status]
                            ),
                            indicator: "green"
                        });

                        loadData();
                    },
                    function() {

                        dialog.prBusy = false;

                        dialog.get_primary_btn()
                            .prop("disabled", false);
                    }
                );
            };
        }

        const dialog =
            new frappe.ui.Dialog(options);

        const parent =
            dialog.fields_dict.details.$wrapper;

        detailLine(parent,
            "Customer", row.customer_name);

        detailLine(parent,
            "Request Type", row.request_type);

        detailLine(parent,
            "Requested By", row.requested_by);

        detailLine(parent,
            "Requested On", row.requested_on);

        detailLine(parent,
            "Business Justification", row.request_reason);

        detailLine(parent,
            "Current Credit Exposure",
            money(profile.total_credit_exposure));

        detailLine(parent,
            "Current Approved Limit",
            money(profile.effective_approved_limit));

        if (row.request_type === "Permanent") {

            detailLine(parent,
                "Requested Limit",
                money(row.requested_limit));

            detailLine(parent,
                "Requested Credit Days",
                row.requested_credit_days);

            detailLine(parent,
                "Exposure at Request",
                money(row.total_exposure));

        } else if (row.request_type === "Temporary") {

            detailLine(parent,
                "Additional Limit",
                money(row.additional_limit));

            detailLine(parent,
                "Proposed Combined Limit",
                money(row.effective_limit));

            detailLine(parent,
                "Valid From", row.valid_from);

            detailLine(parent,
                "Valid Until", row.valid_until);

            detailLine(parent,
                "Exposure at Request",
                money(row.exposure_at_request));

        } else {

            detailLine(parent,
                "Requested Action",
                row.requested_action);

            detailLine(parent,
                "Reason Category",
                row.reason_category);

            detailLine(parent,
                "Review Date", row.review_date);
        }

        if (!allowed) {

            $("<p>")
                .addClass("alert alert-info")
                .css("margin-top", "12px")
                .text(__(
                    "You have read-only access to this decision, or maker-checker restrictions apply."
                ))
                .appendTo(parent);
        }

        dialog.show();
    }

    function loadData() {

        if (busy) return;

        busy = true;

        rpc(
            "get_dashboard",
            {},
            "GET",
            function(result) {

                data = result;

                subtitle.text(
                    data.company +
                    " | " + data.currency +
                    " | " + __("Monitoring Mode")
                );

                renderSummary();

                renderContent();
            },
            function() {
                busy = false;
            }
        );
    }

    page.set_primary_action(
        __("Refresh"),
        loadData,
        "refresh"
    );

    page.add_inner_button(
        __("Permanent Requests"),
        () => frappe.set_route(
            "List", "Credit Limit Request"
        ),
        __("Credit History")
    );

    page.add_inner_button(
        __("Temporary Requests"),
        () => frappe.set_route(
            "List", "Temporary Credit Request"
        ),
        __("Credit History")
    );

    page.add_inner_button(
        __("Hold & Release History"),
        () => frappe.set_route(
            "List", "Credit Hold Request"
        ),
        __("Credit History")
    );

    page.add_inner_button(
        __("Recovery Center"),
        () => frappe.set_route(
            "payment-recovery-center"
        )
    );

    wrapper.pr_credit_reload = loadData;
};

frappe.pages["credit-management-center"].on_page_show =
    function(wrapper) {

        if (wrapper.pr_credit_reload) {

            wrapper.pr_credit_reload();
        }
    };
