frappe.pages["credit-management-center"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Credit Management Center"),
        single_column: true
    });

    const API = "payment_recovery.credit.api.";
    const RISK_API = "payment_recovery.credit.risk_api.";

    // PR LIVE RISK DASHBOARD V1

    let riskSummary = null;
    let riskRefreshSequence = 0;
    let riskRequestSequence = 0;

    const riskState = {
        search: "",
        severity: "All",
        status: "Open",
        page: 1,
        page_size: 25
    };


    // PR PROFESSIONAL CREDIT UI V2
    if (!document.getElementById("pr-credit-ui-v2")) {
        const style = document.createElement("style");
        style.id = "pr-credit-ui-v2";
        style.textContent = `
.pr-credit-center {
    --pr-border: var(--border-color, #e3e8ef);
    --pr-surface: var(--card-bg, #ffffff);
    --pr-muted: var(--text-muted, #64748b);
    --pr-text: var(--text-color, #172b4d);
    color: var(--pr-text);
    padding: 12px 14px 24px !important;
    font-size: 13px;
}

.pr-credit-center .pr-financial-grid {
    display: grid !important;
    grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
    gap: 12px !important;
    margin-bottom: 14px !important;
}

.pr-credit-center .pr-primary-metric {
    min-height: 94px !important;
    padding: 15px !important;
    border-radius: 10px !important;
    border: 1px solid var(--pr-border) !important;
    background: var(--pr-surface) !important;
}

.pr-credit-center .pr-primary-metric > div:first-child {
    font-size: 12px !important;
    font-weight: 500;
}

.pr-credit-center .pr-primary-metric > div:last-child {
    font-size: clamp(16px, 1.5vw, 23px) !important;
    font-weight: 650 !important;
    letter-spacing: -.35px;
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
}

.pr-credit-center .pr-secondary-metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    padding: 14px;
    border: 1px solid var(--pr-border);
    background: var(--pr-surface);
    border-radius: 10px;
    margin-bottom: 16px;
}

.pr-credit-center .pr-secondary-item {
    padding: 4px 10px;
    min-width: 0;
}

.pr-credit-center .pr-secondary-value {
    font-weight: 650;
    font-size: 15px;
    margin-top: 4px;
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
}

.pr-credit-center .pr-risk-overview {
    display: grid;
    grid-template-columns: minmax(310px, .85fr)
                           minmax(360px, 1.15fr);
    gap: 14px;
    align-items: stretch;
    margin-bottom: 18px !important;
}

.pr-credit-center .pr-risk-panel {
    padding: 16px !important;
    border-radius: 10px !important;
    margin: 0 !important;
    min-width: 0;
}

.pr-credit-center h5 {
    font-size: 14px;
    font-weight: 650;
    margin-bottom: 12px;
}

.pr-credit-center .pr-risk-cards {
    grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
    gap: 8px !important;
}

.pr-credit-center .pr-risk-cards > div {
    padding: 10px !important;
    min-width: 0;
}

.pr-credit-center .pr-risk-cards > div > div:last-child {
    font-size: 20px !important;
    font-weight: 650 !important;
}

.pr-credit-center .pr-risk-distribution {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    justify-content: center;
    gap: 20px;
    margin-top: 15px;
    padding-top: 14px;
    border-top: 1px solid var(--pr-border);
}

.pr-credit-center .pr-donut {
    width: 120px;
    height: 120px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex-shrink: 0;
}

.pr-credit-center .pr-donut-center {
    width: 86px;
    height: 86px;
    background: var(--pr-surface);
    border-radius: 50%;
    display: flex;
    align-items: center;
    flex-direction: column;
    justify-content: center;
}

.pr-credit-center .pr-risk-legend {
    flex: 1;
    min-width: 130px;
}

.pr-credit-center .pr-legend-row {
    display: flex;
    gap: 9px;
    align-items: center;
    margin: 7px 0;
}

.pr-credit-center .pr-legend-dot {
    width: 9px;
    height: 9px;
    flex-shrink: 0;
    border-radius: 50%;
}

.pr-credit-center .pr-chart-body {
    max-height: 305px;
    overflow-y: auto;
    padding-right: 8px;
}

.pr-credit-center .pr-chart-item {
    margin-bottom: 10px !important;
}

.pr-credit-center .pr-chart-item button {
    white-space: normal;
    font-size: 12px !important;
    font-weight: 500;
}

.pr-credit-center .pr-tabs {
    gap: 5px !important;
    padding: 6px;
    background: var(--pr-surface);
    border: 1px solid var(--pr-border);
    border-radius: 9px;
    margin-bottom: 14px !important;
}

.pr-credit-center .pr-tabs button {
    border-radius: 6px !important;
    padding: 8px 13px !important;
    min-height: 34px;
    font-size: 12px;
    font-weight: 550;
}

.pr-credit-center .pr-controls {
    margin: 0 0 12px !important;
    padding: 10px;
    background: var(--pr-surface);
    border: 1px solid var(--pr-border);
    border-radius: 9px;
}

.pr-credit-center .pr-controls:empty {
    display: none;
}

.pr-credit-center .pr-controls input,
.pr-credit-center .pr-controls select {
    min-height: 37px;
    border: 1px solid var(--pr-border) !important;
    background-color: var(--pr-surface) !important;
    color: var(--pr-text) !important;
    border-radius: 6px !important;
    padding: 7px 10px !important;
    font-size: 13px !important;
    box-shadow: none;
}

.pr-credit-center .pr-controls input:focus,
.pr-credit-center .pr-controls select:focus {
    border-color: #5086b9 !important;
    outline: 2px solid rgba(80, 134, 185, .16);
}

.pr-credit-center .table-responsive,
.pr-credit-profile-v2 .table-responsive {
    border: 1px solid var(--border-color);
    border-radius: 9px;
    overflow-x: auto;
    background: var(--card-bg);
}

.pr-credit-center table,
.pr-credit-profile-v2 table {
    margin-bottom: 0 !important;
    border: 0 !important;
    font-size: 12px !important;
}

.pr-credit-center table th,
.pr-credit-profile-v2 table th {
    font-size: 11px !important;
    font-weight: 650 !important;
    padding: 11px 10px !important;
    background: var(--subtle-fg, var(--card-bg));
    border: 0 !important;
    border-bottom: 1px solid var(--border-color) !important;
    vertical-align: middle !important;
}

.pr-credit-center table td,
.pr-credit-profile-v2 table td {
    padding: 10px !important;
    border: 0 !important;
    border-bottom: 1px solid var(--border-color) !important;
    vertical-align: middle !important;
}

.pr-credit-center table tbody tr:last-child td {
    border-bottom: 0 !important;
}

.pr-credit-center .pr-number,
.pr-credit-profile-v2 .pr-number {
    text-align: right !important;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}

.pr-credit-center .pr-count {
    font-size: 11px;
    margin-left: 6px;
    opacity: .85;
}

.pr-credit-center .pr-filter-field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 110px;
}

.pr-credit-center .pr-filter-label {
    font-size: 11px;
    font-weight: 550;
    color: var(--pr-muted);
}

.pr-credit-profile-v2 {
    font-size: 13px;
}

.pr-credit-profile-v2 .pr-profile-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}

.pr-credit-profile-v2 .pr-profile-section {
    min-width: 0;
    padding: 14px;
    background: var(--card-bg);
    border: 1px solid var(--border-color);
    border-radius: 9px;
}

.pr-credit-profile-v2 .pr-profile-section h5 {
    margin-top: 0 !important;
    font-weight: 650;
}

.pr-credit-profile-v2 .pr-profile-section strong {
    overflow-wrap: anywhere;
    min-width: 0;
}

@media (max-width: 1100px) {
    .pr-credit-center .pr-risk-overview {
        grid-template-columns: 1fr;
    }
}

@media (max-width: 850px) {
    .pr-credit-center .pr-financial-grid,
    .pr-credit-center .pr-secondary-metrics {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }

    .pr-credit-profile-v2 .pr-profile-grid {
        grid-template-columns: 1fr;
    }
}

@media (max-width: 520px) {
    .pr-credit-center {
        padding: 8px !important;
    }

    .pr-credit-center .pr-primary-metric {
        padding: 10px !important;
    }

    .pr-credit-center .pr-risk-cards {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }

    .pr-credit-center .pr-tabs button {
        flex: 1 1 40%;
    }
}
`;
        document.head.appendChild(style);
    }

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
        .addClass("pr-financial-grid")
        .css({
            display: "grid",
            gridTemplateColumns:
                "repeat(auto-fit, minmax(195px, 1fr))",
            gap: "12px",
            marginBottom: "22px"
        })
        .appendTo(root);

    const secondaryMetrics = $("<div>")
        .addClass("pr-secondary-metrics")
        .appendTo(root);

    const riskOverview = $("<div>")
        .addClass("pr-risk-overview")
        .css("margin-bottom", "22px")
        .appendTo(root);

    const tabs = $("<div>")
        .addClass("pr-tabs")
        .css({
            display: "flex",
            gap: "8px",
            flexWrap: "wrap",
            marginBottom: "18px"
        })
        .appendTo(root);

    const controls = $("<div>")
        .addClass("pr-controls")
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
            .addClass("pr-primary-metric")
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
        secondaryMetrics.empty();

        const s = data.summary;

        metric(
            "Total Credit Exposure",
            money(s.net_credit_exposure)
        );

        metric(
            "Outstanding Receivables",
            money(s.financial_outstanding)
        );

        metric(
            "Unbilled Sales Orders",
            money(s.sales_order_exposure)
        );

        metric(
            "Approved Credit Policies",
            s.configured_policies + " / " +
                s.eligible_customers
        );

        [
            ["Commercial Customers", s.customers],
            ["Unbilled Deliveries", money(s.delivery_exposure)],
            ["Effective Approved Limits",
                money(s.effective_approved_limits)],
            ["Available Policy Credit",
                money(s.available_credit)],
            ["Unconfigured Policies", s.unconfigured_policies],
            ["Over Limit", s.over_limit],
            ["Credit Holds", s.on_hold],
            ["Pending Approvals", s.pending_approvals]
        ].forEach(item => {

            const box = $("<div>")
                .addClass("pr-secondary-item")
                .appendTo(secondaryMetrics);

            $("<div>")
                .addClass("text-muted small")
                .text(__(item[0]))
                .appendTo(box);

            $("<div>")
                .addClass("pr-secondary-value")
                .text(item[1])
                .appendTo(box);
        });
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
                .toggleClass(
                    "pr-number",
                    /outstanding|exposure|limit|available credit|pending orders|utilization|billed %/i.test(label)
                )
                .css("white-space", "nowrap")
                .text(__(label))
                .appendTo(tr);
        });

        return $("<tbody>").appendTo(table);
    }

    function cell(tr, value) {

        const table = tr.closest("table");

        const column = tr.children("td").length;

        const numeric = table
            .find("thead th")
            .eq(column)
            .hasClass("pr-number");

        return $("<td>")
            .toggleClass("pr-number", numeric)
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

        const s = data.summary;

        [
            ["Customers", "Customers", s.customers],
            ["Risks", "Risk Register",
                riskSummary
                    ? riskSummary.summary.open_records
                    : null],
            ["Approvals", "Pending Approvals", s.pending_approvals],
            ["Holds", "Credit Holds", s.on_hold]
        ].forEach(item => {

            const tab = button(
                tabs,
                item[1],
                function() {

                    riskRequestSequence++;
                    currentTab = item[0];
                    renderContent();
                },
                currentTab === item[0]
            );

            tab.attr(
                "aria-pressed",
                String(currentTab === item[0])
            );

            if (item[2] != null) {

                $("<span>")
                    .addClass("pr-count")
                    .text("· " + item[2])
                    .appendTo(tab);
            }
        });
    }


    function updateCustomerRiskCells() {

        root.find(".pr-customer-risk").each(function() {

            const target = $(this);

            const customer = target.data("prCustomer");

            target.empty();

            if (!riskSummary || !riskSummary.customer_risks) {

                target.text(__("Not available"));
                return;
            }

            const severity =
                riskSummary.customer_risks[customer];

            if (severity) {

                riskSeverity(target, severity);

            } else {

                target.text(__("No open risk"));
            }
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
                "Risk Severity",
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

                $("<td>")
                    .addClass("pr-customer-risk")
                    .data("prCustomer", row.customer)
                    .appendTo(tr);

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

        search.on("input", function() {
            draw();
            updateCustomerRiskCells();
        });

        filter.on("change", function() {
            draw();
            updateCustomerRiskCells();
        });

        draw();
        updateCustomerRiskCells();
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


    function riskRpc(method, args, success, failure) {

        return frappe.call({
            method: RISK_API + method,
            args: args || {},
            type: "GET",
            freeze: false,

            callback(response) {

                if (!response.exc && response.message) {

                    success(response.message);

                } else if (failure) {

                    failure();
                }
            },

            error() {

                if (failure) failure();
            }
        });
    }


    function riskSeverity(parent, severity) {

        const colors = {
            Critical: "red",
            High: "orange",
            Warning: "yellow",
            Review: "blue",
            Normal: "green"
        };

        return $("<span>")
            .addClass(
                "indicator-pill " +
                (colors[severity] || "gray")
            )
            .text(__(severity || "Unknown"))
            .appendTo(parent);
    }


    function riskPanel(parent) {

        return $("<div>")
            .addClass("pr-risk-panel")
            .css({
                border: "1px solid var(--border-color)",
                background: "var(--card-bg)",
                borderRadius: "12px",
                padding: "16px"
            })
            .appendTo(parent);
    }


    function riskError(parent) {

        parent.empty();

        $("<div>")
            .addClass("text-muted")
            .text(__(
                "Risk information could not be loaded."
            ))
            .appendTo(parent);
    }



    function drawRiskDistribution(parent, result) {

        parent.find(".pr-risk-distribution").remove();

        const colors = [
            ["Critical", "#d63939"],
            ["High", "#df813b"],
            ["Warning", "#c6a032"],
            ["Review", "#4387c9"]
        ];

        const counts = result.severity_counts;

        const total = colors.reduce(
            (sum, item) =>
                sum + Number(counts[item[0]] || 0),
            0
        );

        const container = $("<div>")
            .addClass("pr-risk-distribution")
            .appendTo(parent);

        let offset = 0;

        const segments = [];

        colors.forEach(item => {

            const count = Number(
                counts[item[0]] || 0
            );

            if (!count || !total) return;

            const next = offset + count / total * 100;

            segments.push(
                item[1] + " " + offset + "% " +
                next + "%"
            );

            offset = next;
        });

        const ring = $("<div>")
            .addClass("pr-donut")
            .attr({
                role: "img",
                "aria-label":
                    colors.map(item =>
                        item[0] + ": " +
                        (counts[item[0]] || 0)
                    ).join(", ")
            })
            .css(
                "background",
                total
                    ? "conic-gradient(" +
                        segments.join(", ") + ")"
                    : "var(--border-color)"
            )
            .appendTo(container);

        const center = $("<div>")
            .addClass("pr-donut-center")
            .appendTo(ring);

        $("<strong>")
            .css("font-size", "25px")
            .text(total)
            .appendTo(center);

        $("<span>")
            .addClass("text-muted small")
            .text(__("Open risks"))
            .appendTo(center);

        const legend = $("<div>")
            .addClass("pr-risk-legend")
            .appendTo(container);

        colors.forEach(item => {

            const row = $("<div>")
                .addClass("pr-legend-row")
                .appendTo(legend);

            $("<span>")
                .addClass("pr-legend-dot")
                .css("background", item[1])
                .appendTo(row);

            $("<span>")
                .text(__(item[0]))
                .appendTo(row);

            $("<strong>")
                .css("margin-left", "auto")
                .text(counts[item[0]] || 0)
                .appendTo(row);
        });
    }


    function riskDateTime(value) {

        if (!value) return "—";

        return String(value)
            .replace("T", " ")
            .replace(/\.\d+$/, "");
    }


    function riskTitle(code) {

        const labels = {
            OVERDUE_RECEIVABLES: "Overdue receivables",
            AGING_30_PLUS: "Receivables overdue 30+ days",
            AGING_60_PLUS: "Receivables overdue 60+ days",
            AGING_90_PLUS: "Receivables overdue 90+ days",
            UNALLOCATED_CREDIT: "Unallocated payment credit",
            ZERO_NET_OPEN_VOUCHERS: "Zero-net open vouchers",
            AGING_RECONCILIATION_MISMATCH: "Accounting reconciliation mismatch",
            POLICY_MISSING: "Missing credit policy",
            CREDIT_LIMIT_EXCEEDED: "Credit limit exceeded",
            CREDIT_LIMIT_REACHED: "Credit limit reached",
            NEAR_CREDIT_LIMIT: "Near credit limit",
            ACTIVE_CREDIT_HOLD: "Active credit hold",
            HOLD_REVIEW_DUE: "Credit hold review due",
            TEMPORARY_CREDIT_EXPIRING: "Temporary credit expiring",
            OVERDUE_SALES_ORDERS: "Overdue sales orders",
            PAYMENT_TERMS_MISSING: "Missing payment terms",
            BALANCE_DIFFERENCE: "Balance discrepancy",
            BROKEN_PAYMENT_COMMITMENT: "Broken payment commitment"
        };

        return __(
            labels[code] ||
            String(code || "").replace(/_/g, " ")
        );
    }


    // PR AGING INTELLIGENCE UI V1

    function renderAgingIntelligence(parent, result) {

        parent.find(".pr-aging-intelligence").remove();

        const section = $("<div>")
            .addClass("pr-aging-intelligence")
            .css({
                borderTop: "1px solid var(--border-color)",
                marginTop: "18px",
                paddingTop: "16px"
            })
            .appendTo(parent);

        $("<h5>")
            .css({
                marginTop: "0",
                marginBottom: "8px"
            })
            .text(__("Receivable Aging Intelligence"))
            .appendTo(section);

        const data = result.aging_summary;

        if (!data) {

            $("<div>")
                .addClass("text-muted small")
                .text(__("Aging summary unavailable."))
                .appendTo(section);

            return;
        }

        const active = Boolean(
            result.aging_automation_enabled
        );

        const hasSnapshot = Boolean(
            data.latest_detection
        );

        $("<div>")
            .addClass("text-muted small")
            .css("margin-bottom", "12px")
            .text(
                (
                    active
                        ? __("Aging monitoring enabled")
                        : __("Aging automation disabled")
                )
                + " | "
                + __("Latest open-risk detection")
                + ": "
                + (
                    hasSnapshot
                        ? riskDateTime(data.latest_detection)
                        : __("No open-risk snapshot")
                )
            )
            .appendTo(section);

        const grid = $("<div>")
            .css({
                display: "grid",
                gridTemplateColumns:
                    "repeat(auto-fit, minmax(185px, 1fr))",
                gap: "12px"
            })
            .appendTo(section);

        const currency = String(
            result.currency || ""
        );

        function amount(value) {

            if (
                value === null
                || value === undefined
                || !Number.isFinite(Number(value))
            ) {
                return "—";
            }

            return currency + " "
                + Number(value).toLocaleString(
                    "en-PK",
                    {
                        minimumFractionDigits: 2,
                        maximumFractionDigits: 2
                    }
                );
        }

        function addCard(label, value, detail, color) {

            const card = $("<div>")
                .css({
                    border:
                        "1px solid var(--border-color)",
                    borderTop:
                        "3px solid " + color,
                    borderRadius: "10px",
                    padding: "15px",
                    minHeight: "110px",
                    background: "var(--card-bg)"
                })
                .appendTo(grid);

            $("<div>")
                .addClass("text-muted small")
                .text(__(label))
                .appendTo(card);

            $("<div>")
                .css({
                    fontSize: "22px",
                    fontWeight: "650",
                    margin: "8px 0 5px",
                    overflowWrap: "anywhere"
                })
                .text(value)
                .appendTo(card);

            $("<div>")
                .addClass("text-muted small")
                .text(detail)
                .appendTo(card);
        }

        addCard(
            "Detected collectible overdue",
            hasSnapshot
                ? amount(data.collectible_overdue)
                : "—",
            String(data.overdue_customers || 0)
                + " " + __("customer conditions"),
            "#c6a032"
        );

        addCard(
            "Unallocated payment credits",
            hasSnapshot
                ? amount(data.unallocated_credit_amount)
                : "—",
            String(data.unallocated_credit_customers || 0)
                + " " + __("customer accounts"),
            "#4387c9"
        );

        addCard(
            "Accounting review",
            hasSnapshot
                ? String(data.accounting_review_customers || 0)
                : "—",
            __("Zero-net accounts")
                + ": "
                + String(data.zero_net_customers || 0),
            "#7b8da3"
        );

        addCard(
            "Open aging conditions",
            String(data.open_conditions || 0),
            String(data.customers_at_risk || 0)
                + " " + __("unique customers"),
            "#4387c9"
        );

        // PR AGING FRESHNESS UI V1

        const freshCount = Number(
            data.fresh_conditions || 0
        );

        const staleCount = Number(
            data.stale_conditions || 0
        );

        const freshnessWindow = Number(
            data.freshness_minutes || 45
        );

        if (
            data.freshness_status
            === "STALE_RECORDS_PRESENT"
        ) {

            $("<div>")
                .addClass("alert alert-warning")
                .css({
                    marginTop: "12px",
                    marginBottom: "8px"
                })
                .text(
                    __("Stale aging conditions")
                    + ": "
                    + staleCount
                    + " | "
                    + __("Affected customers")
                    + ": "
                    + Number(
                        data.stale_customers || 0
                    )
                    + ". "
                    + __(
                        "These stored amounts require reassessment and are excluded from aging management alerts."
                    )
                )
                .appendTo(section);

        } else if (
            active
            && data.freshness_status
                === "RECENT_DETECTION"
        ) {

            $("<div>")
                .css({
                    marginTop: "12px",
                    fontSize: "12px",
                    color: "var(--text-muted)"
                })
                .text(
                    __("Recently detected conditions")
                    + ": "
                    + freshCount
                    + " | "
                    + __("Freshness window")
                    + ": "
                    + freshnessWindow
                    + " "
                    + __("minutes")
                )
                .appendTo(section);
        }

        if (data.accounting_mismatch_customers > 0) {

            $("<div>")
                .addClass("alert alert-warning")
                .css("margin-top", "12px")
                .text(
                    __("Accounting mismatches")
                    + ": "
                    + data.accounting_mismatch_customers
                )
                .appendTo(section);
        }

        const breakdown = $("<div>")
            .css({
                display: "flex",
                flexWrap: "wrap",
                gap: "8px",
                marginTop: "12px"
            })
            .appendTo(section);

        Object.entries(data.risk_counts || {})
            .sort((a, b) => b[1] - a[1])
            .forEach(([code, count]) => {

                $("<span>")
                    .css({
                        border:
                            "1px solid var(--border-color)",
                        borderRadius: "6px",
                        padding: "5px 9px",
                        fontSize: "12px"
                    })
                    .text(
                        riskTitle(code)
                        + ": "
                        + count
                    )
                    .appendTo(breakdown);
            });

        $("<p>")
            .addClass("text-muted small")
            .css({
                marginTop: "12px",
                marginBottom: "0"
            })
            .text(__(
                "Stored threshold-based risk conditions, not a live receivable balance. Unallocated credits and accounting review amounts are not additional recovery demands. Open records can remain when a later assessment requires verification."
            ))
            .appendTo(section);
    }


    function renderRiskOverview() {

        const sequence = ++riskRefreshSequence;

        riskSummary = null;

        riskOverview.empty();

        const panel = riskPanel(riskOverview);

        $("<h5>")
            .text(__("Credit Risk Overview"))
            .css("margin-top", "0")
            .appendTo(panel);

        const statusLine = $("<div>")
            .addClass("text-muted small")
            .css("margin-bottom", "12px")
            .text(__("Loading risk information..."))
            .appendTo(panel);

        const cards = $("<div>")
            .addClass("pr-risk-cards")
            .css({
                display: "grid",
                gridTemplateColumns:
                    "repeat(auto-fit, minmax(125px, 1fr))",
                gap: "10px"
            })
            .appendTo(panel);

        const chart = riskPanel(riskOverview)
            .css("margin-top", "14px");

        $("<h5>")
            .css("margin-top", "0")
            .text(__("Top 10 Customer Exposure"))
            .appendTo(chart);

        const chartBody = $("<div>")
            .addClass("pr-chart-body")
            .text(__("Loading exposure..."))
            .appendTo(chart);

        riskRpc(
            "get_risk_summary",
            {},
            function(result) {

                if (sequence !== riskRefreshSequence) {
                    return;
                }

                riskSummary = result;

                renderTabs();

                drawRiskDistribution(panel, result);

                renderAgingIntelligence(panel, result);

                updateCustomerRiskCells();

                statusLine.text(
                    (
                        result.automation_enabled
                            ? __("Monitoring active")
                            : __("Automation disabled")
                    )
                    + " | "
                    + __("Last detection")
                    + ": "
                    + riskDateTime(
                        result.latest_detection
                    )
                    + " | "
                    + __("Sales blocking OFF")
                );

                cards.empty();

                const counts =
                    result.customer_severity_counts;

                [
                    ["Critical", "#d63939"],
                    ["High", "#df813b"],
                    ["Warning", "#c6a032"],
                    ["Review", "#4387c9"]
                ].forEach(item => {

                    const card = $("<div>")
                        .css({
                            border:
                                "1px solid var(--border-color)",
                            borderTop:
                                "3px solid " + item[1],
                            borderRadius: "8px",
                            padding: "12px"
                        })
                        .appendTo(cards);

                    $("<div>")
                        .addClass("text-muted small")
                        .text(__(item[0]))
                        .appendTo(card);

                    $("<div>")
                        .css({
                            fontSize: "26px",
                            fontWeight: "600",
                            marginTop: "5px"
                        })
                        .text(counts[item[0]] || 0)
                        .appendTo(card);
                });

                [
                    [
                        "Open Risk Conditions",
                        result.summary.open_records
                    ],
                    [
                        "Resolved Conditions",
                        result.summary.resolved_records
                    ]
                ].forEach(item => {

                    const card = riskPanel(cards)
                        .css("padding", "12px");

                    $("<div>")
                        .addClass("text-muted small")
                        .text(__(item[0]))
                        .appendTo(card);

                    $("<div>")
                        .css({
                            fontSize: "26px",
                            fontWeight: "600"
                        })
                        .text(item[1])
                        .appendTo(card);
                });
            },
            function() {

                if (sequence === riskRefreshSequence) {

                    riskError(panel);
                }
            }
        );

        riskRpc(
            "get_top_exposure",
            {limit: 10},
            function(result) {

                if (sequence !== riskRefreshSequence) {
                    return;
                }

                chartBody.empty();

                const rows = result.customers || [];

                if (!rows.length) {

                    empty(
                        chartBody,
                        "No positive customer exposure"
                    );

                    return;
                }

                const maximum = Math.max(
                    ...rows.map(row =>
                        Number(row.total_credit_exposure)
                    ),
                    1
                );

                rows.forEach(row => {

                    const item = $("<div>")
                        .addClass("pr-chart-item")
                        .css("margin-bottom", "14px")
                        .appendTo(chartBody);

                    const label = $("<div>")
                        .css({
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            flexWrap: "wrap",
                            gap: "8px",
                            marginBottom: "5px"
                        })
                        .appendTo(item);

                    $("<button>")
                        .attr("type", "button")
                        .addClass("btn btn-link btn-sm")
                        .css({
                            padding: "0",
                            textAlign: "left"
                        })
                        .text(row.customer_name)
                        .on("click", () =>
                            openProfile(row.customer)
                        )
                        .appendTo(label);

                    $("<strong>")
                        .text(
                            money(
                                row.total_credit_exposure
                            )
                        )
                        .appendTo(label);

                    const track = $("<div>")
                        .css({
                            height: "8px",
                            borderRadius: "6px",
                            background:
                                "var(--border-color)",
                            overflow: "hidden"
                        })
                        .appendTo(item);

                    $("<div>")
                        .css({
                            height: "8px",
                            width: (
                                Math.max(
                                    0,
                                    Math.min(
                                        100,
                                        Number(
                                            row.total_credit_exposure
                                        ) / maximum * 100
                                    )
                                )
                            ) + "%",
                            background: "#5086b9",
                            borderRadius: "6px"
                        })
                        .appendTo(track);
                });

                $("<div>")
                    .addClass("text-muted small")
                    .text(__(
                        "Exposure includes receivables and unbilled orders or deliveries. Risk severity is based on the latest register synchronization."
                    ))
                    .appendTo(chartBody);
            },
            function() {

                if (sequence === riskRefreshSequence) {

                    riskError(chartBody);
                }
            }
        );
    }


    function showRiskDetails(name) {

        riskRpc(
            "get_risk_details",
            {name},
            function(row) {

                const dialog = new frappe.ui.Dialog({
                    title: __("Credit Risk Details"),
                    size: "large",
                    fields: [{
                        fieldtype: "HTML",
                        fieldname: "details"
                    }]
                });

                const parent =
                    dialog.fields_dict.details.$wrapper;

                const head = $("<div>")
                    .css({
                        display: "flex",
                        gap: "10px",
                        marginBottom: "12px"
                    })
                    .appendTo(parent);

                riskSeverity(head, row.severity);

                badge(head, row.risk_status);

                [
                    ["Customer", row.customer_name],
                    ["Customer ID", row.customer],
                    ["Risk Code", row.risk_code],
                    ["Risk Description", row.risk_message],
                    ["Exposure at Detection",
                        money(row.credit_exposure)],
                    ["Approved Limit",
                        money(row.effective_approved_limit)],
                    ["Risk Amount",
                        row.risk_amount == null
                            ? __("Not Available")
                            : money(row.risk_amount)],
                    ["Recovery Officer", row.assigned_user],
                    ["First Detected",
                        riskDateTime(row.first_detected_on)],
                    ["Last Detected",
                        riskDateTime(row.last_detected_on)],
                    ["Occurrence Count", row.occurrence_count],
                    ["Last Reopened", row.last_reopened_on],
                    ["Last Resolved", row.resolved_on],
                    ["Resolution Reason", row.resolution_reason]
                ].forEach(item => {

                    detailLine(
                        parent,
                        item[0],
                        item[1]
                    );
                });

                button(
                    parent,
                    "Customer Profile",
                    function() {

                        dialog.hide();

                        openProfile(row.customer);
                    }
                ).css("margin-top", "15px");

                dialog.show();
            }
        );
    }


    function renderRiskTable(parent, rows) {

        if (!rows.length) {

            empty(parent, "No matching risk records");

            return;
        }

        const body = makeTable(parent, [
            "Customer",
            "Severity",
            "Risk Condition",
            "Risk Amount",
            "Exposure at Detection",
            "Status",
            "Last Detected",
            "Actions"
        ]);

        rows.forEach(row => {

            const tr = $("<tr>").appendTo(body);

            const customerCell = $("<td>")
                .appendTo(tr);

            $("<button>")
                .attr("type", "button")
                .addClass("btn btn-link btn-sm")
                .text(row.customer_name)
                .on("click", () =>
                    openProfile(row.customer)
                )
                .appendTo(customerCell);

            riskSeverity(
                $("<td>").appendTo(tr),
                row.severity
            );

            const condition = $("<td>")
                .css({
                    minWidth: "200px",
                    maxWidth: "380px",
                    whiteSpace: "normal"
                })
                .appendTo(tr);

            $("<strong>")
                .text(
                    riskTitle(row.risk_code)
                )
                .appendTo(condition);

            $("<div>")
                .addClass("text-muted small")
                .text(row.risk_message)
                .appendTo(condition);

            cell(
                tr,
                row.risk_amount === null
                || row.risk_amount === undefined
                    ? "—"
                    : money(row.risk_amount)
            ).css({
                textAlign: "right",
                whiteSpace: "nowrap"
            });

            cell(
                tr,
                money(row.credit_exposure)
            ).css({
                textAlign: "right",
                whiteSpace: "nowrap"
            });

            cell(tr, row.risk_status);

            cell(tr, riskDateTime(row.last_detected_on));

            button(
                $("<td>").appendTo(tr),
                "Details",
                () => showRiskDetails(row.name)
            );
        });
    }


    function renderRisks() {

        controls.empty();

        content.empty();

        const form = $("<div>")
            .css({
                display: "flex",
                gap: "8px",
                flexWrap: "wrap",
                width: "100%",
                padding: "0 15px 12px"
            })
            .appendTo(controls);

        const search = $("<input>")
            .addClass("form-control")
            .attr({
                "aria-label": __("Search risk records"),
                placeholder: __(
                    "Search customer or risk condition"
                ),
                maxlength: 140
            })
            .css({
                flex: "1 1 240px"
            })
            .val(riskState.search)
            .appendTo(form);

        function makeFilter(options, current, label) {

            const field = $("<div>")
                .addClass("pr-filter-field")
                .appendTo(form);

            $("<span>")
                .addClass("pr-filter-label")
                .text(__(label))
                .appendTo(field);

            const input = $("<select>")
                .addClass("form-control")
                .css({
                    flex: "0 1 150px"
                })
                .attr("aria-label", __(label))
                .appendTo(field);

            options.forEach(option => {

                $("<option>")
                    .val(option)
                    .text(__(option))
                    .appendTo(input);
            });

            input.val(current);

            return input;
        }

        const severity = makeFilter(
            ["All", "Critical", "High", "Warning", "Review"],
            riskState.severity, "Severity"
        );

        const status = makeFilter(
            ["All", "Open", "Resolved"],
            riskState.status, "Risk status"
        );

        const size = makeFilter(
            ["10", "25", "50", "100"],
            String(riskState.page_size), "Rows per page"
        );

        function loadRecords() {

            const request = ++riskRequestSequence;

            content.empty();

            $("<p>")
                .addClass("text-muted")
                .text(__("Loading risk records..."))
                .appendTo(content);

            riskRpc(
                "get_risk_records",
                {...riskState},
                function(result) {

                    if (
                        request !== riskRequestSequence ||
                        currentTab !== "Risks"
                    ) {

                        return;
                    }

                    content.empty();

                    $("<div>")
                        .addClass("text-muted small")
                        .css("margin-bottom", "10px")
                        .text(
                            result.total +
                            " " +
                            __("matching risk conditions")
                        )
                        .appendTo(content);

                    renderRiskTable(
                        content,
                        result.records
                    );

                    const footer = $("<div>")
                        .css({
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                            flexWrap: "wrap",
                            gap: "10px",
                            marginTop: "14px"
                        })
                        .appendTo(content);

                    button(
                        footer,
                        "Previous",
                        function() {

                            riskState.page--;

                            loadRecords();
                        }
                    ).prop(
                        "disabled",
                        !result.has_previous
                    );

                    $("<span>")
                        .addClass("text-muted")
                        .text(
                            __("Page") + " " +
                            result.page + " / " +
                            Math.max(
                                result.total_pages,
                                1
                            )
                        )
                        .appendTo(footer);

                    button(
                        footer,
                        "Next",
                        function() {

                            riskState.page++;

                            loadRecords();
                        }
                    ).prop(
                        "disabled",
                        !result.has_next
                    );
                },
                function() {

                    if (
                        request === riskRequestSequence &&
                        currentTab === "Risks"
                    ) {

                        riskError(content);
                    }
                }
            );
        }

        function applyFilters() {

            riskState.search = String(
                search.val() || ""
            ).trim();

            riskState.severity = severity.val();

            riskState.status = status.val();

            riskState.page_size = Number(size.val());

            riskState.page = 1;

            loadRecords();
        }

        button(
            form,
            "Search",
            applyFilters,
            true
        );

        search.on("keydown", function(event) {

            if (event.key === "Enter") {

                event.preventDefault();

                applyFilters();
            }
        });

        severity.on("change", applyFilters);

        status.on("change", applyFilters);

        size.on("change", applyFilters);

        loadRecords();
    }


    function showCustomerRiskHistory(customer) {

        const dialog = new frappe.ui.Dialog({
            title: __("Customer Risk History"),
            size: "extra-large",
            fields: [{
                fieldtype: "HTML",
                fieldname: "risks"
            }]
        });

        const parent =
            dialog.fields_dict.risks.$wrapper;

        let pageNumber = 1;

        function loadHistory() {

            parent.empty();

            $("<div>")
                .addClass("text-muted")
                .text(__("Loading customer risks..."))
                .appendTo(parent);

            riskRpc(
                "get_customer_risks",
                {
                    customer,
                    status: "All",
                    page: pageNumber,
                    page_size: 25
                },
                function(result) {

                    parent.empty();

                    $("<p>")
                        .addClass("text-muted")
                        .text(
                            result.total + " " +
                            __("risk conditions")
                        )
                        .appendTo(parent);

                    renderRiskTable(
                        parent,
                        result.records
                    );

                    const footer = $("<div>")
                        .css({
                            display: "flex",
                            gap: "10px",
                            justifyContent: "space-between"
                        })
                        .appendTo(parent);

                    button(
                        footer,
                        "Previous",
                        () => {
                            pageNumber--;
                            loadHistory();
                        }
                    ).prop(
                        "disabled",
                        !result.has_previous
                    );

                    button(
                        footer,
                        "Next",
                        () => {
                            pageNumber++;
                            loadHistory();
                        }
                    ).prop(
                        "disabled",
                        !result.has_next
                    );
                },
                () => riskError(parent)
            );
        }

        dialog.show();

        loadHistory();
    }


    function renderContent() {

        if (!data) return;

        renderTabs();

        if (currentTab === "Risks") {

            renderRisks();

        } else if (currentTab === "Approvals") {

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
            dialog.fields_dict.profile.$wrapper
                .addClass("pr-credit-profile-v2");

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

        const profileGrid = $("<div>")
            .addClass("pr-profile-grid")
            .css("margin-top", "14px")
            .appendTo(parent);

        const financialPanel = $("<div>")
            .addClass("pr-profile-section")
            .appendTo(profileGrid);

        const policyPanel = $("<div>")
            .addClass("pr-profile-section")
            .appendTo(profileGrid);

        section(financialPanel, "Financial Exposure");

        detailLine(
            financialPanel,
            "Outstanding Receivables",
            money(profile.financial_outstanding)
        );

        detailLine(
            financialPanel,
            "Unbilled Sales Orders",
            money(profile.sales_order_exposure)
        );

        detailLine(
            financialPanel,
            "Unbilled Deliveries",
            money(profile.delivery_exposure)
        );

        detailLine(
            financialPanel,
            "Total Credit Exposure",
            money(profile.total_credit_exposure)
        );

        section(policyPanel, "Approved Credit Policy");

        detailLine(
            policyPanel,
            "Native ERPNext Credit Limit",
            profile.native_erpnext_limit > 0
                ? money(profile.native_erpnext_limit)
                : __("Not Configured")
        );

        detailLine(
            policyPanel,
            "Permanent Approved Limit",
            money(profile.permanent_approved_limit)
        );

        detailLine(
            policyPanel,
            "Temporary Additional Limit",
            money(profile.temporary_additional_limit)
        );

        detailLine(
            policyPanel,
            "Temporary Facility Expiry",
            profile.temporary_expiry
        );

        detailLine(
            policyPanel,
            "Effective Approved Limit",
            money(profile.effective_approved_limit)
        );

        detailLine(
            policyPanel,
            "Available Policy Credit",
            money(profile.policy_available_credit)
        );

        detailLine(
            policyPanel,
            "Approved Credit Days",
            profile.approved_credit_days
        );

        detailLine(
            policyPanel,
            "Credit Hold",
            profile.credit_hold
                ? __("On Hold")
                : __("Not Held")
        );

        detailLine(
            policyPanel,
            "Hold Review Date",
            profile.hold_details.review_date
        );

        detailLine(
            policyPanel,
            "Recovery Officer",
            profile.assigned_user
        );

        if (profile.credit_hold) {

            detailLine(
                policyPanel,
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

        // PR CUSTOMER 360 INTEGRATION

        button(
            actions,
            "Customer 360",
            function() {

                dialog.hide();

                frappe.route_options = {
                    customer: profile.customer
                };

                frappe.set_route("customer-360");
            },
            true
        );

        button(
            actions,
            "Risk History",
            function() {

                dialog.hide();

                showCustomerRiskHistory(
                    profile.customer
                );
            }
        );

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

                renderRiskOverview();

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
