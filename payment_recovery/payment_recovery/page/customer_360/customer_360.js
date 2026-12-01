
frappe.pages["customer-360"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Customer 360"),
        single_column: true
    });

    const API = "payment_recovery.customer360.api.";

    // PR CUSTOMER 360 UI V1

    if (!document.getElementById("pr360-style-v1")) {

        const style = document.createElement("style");

        style.id = "pr360-style-v1";

        style.textContent = `
            .pr360 {
                color: var(--text-color);
                padding: 12px 10px 28px;
                font-size: 13px;
            }

            .pr360 .pr360-panel {
                background: var(--card-bg);
                border: 1px solid var(--border-color);
                border-radius: 10px;
                padding: 15px;
                margin-bottom: 12px;
                min-width: 0;
            }

            .pr360 .pr360-grid {
                display: grid;
                grid-template-columns:
                    repeat(4, minmax(0, 1fr));
                gap: 12px;
                margin-bottom: 12px;
            }

            .pr360 .pr360-grid .pr360-panel {
                margin-bottom: 0;
            }

            .pr360 .pr360-two {
                display: grid;
                grid-template-columns:
                    repeat(2, minmax(0, 1fr));
                gap: 12px;
                align-items: start;
            }

            .pr360 .pr360-value {
                font-size: clamp(17px, 1.5vw, 24px);
                font-weight: 650;
                font-variant-numeric: tabular-nums;
                margin-top: 7px;
                overflow-wrap: anywhere;
            }

            .pr360 .pr360-toolbar {
                display: flex;
                align-items: end;
                flex-wrap: wrap;
                gap: 10px;
            }

            .pr360 input,
            .pr360 select {
                min-height: 36px;
                border: 1px solid var(--border-color);
                background: var(--card-bg);
                color: var(--text-color);
                border-radius: 6px;
                padding: 7px 10px;
            }

            .pr360 .pr360-tabs {
                display: flex;
                flex-wrap: wrap;
                gap: 5px;
                padding: 6px;
                border: 1px solid var(--border-color);
                border-radius: 9px;
                background: var(--card-bg);
                margin-bottom: 12px;
            }

            .pr360 .pr360-tabs button {
                padding: 8px 12px;
                font-weight: 550;
                border-radius: 6px;
            }

            .pr360 .pr360-line {
                display: flex;
                justify-content: space-between;
                gap: 12px;
                padding: 8px 0;
                border-bottom: 1px solid var(--border-color);
            }

            .pr360 .pr360-line strong {
                text-align: right;
                overflow-wrap: anywhere;
                min-width: 0;
            }

            .pr360 h5 {
                font-weight: 650;
                margin: 0 0 12px;
            }

            .pr360 .table-responsive {
                border: 1px solid var(--border-color);
                border-radius: 8px;
                background: var(--card-bg);
                overflow-x: auto;
            }

            .pr360 table {
                font-size: 12px;
                margin: 0;
            }

            .pr360 th,
            .pr360 td {
                padding: 10px !important;
                vertical-align: middle !important;
                border-color: var(--border-color) !important;
            }

            .pr360 th {
                font-size: 11px;
                white-space: nowrap;
                background:
                    var(--subtle-fg, var(--card-bg));
            }

            .pr360 .pr360-number {
                text-align: right;
                font-variant-numeric: tabular-nums;
                white-space: nowrap;
            }

            .pr360 .pr360-search-results {
                max-height: 330px;
                overflow-y: auto;
                margin-top: 12px;
            }

            .pr360 .pr360-customer-row {
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 10px;
                padding: 10px 4px;
                border-bottom:
                    1px solid var(--border-color);
            }

            .pr360 .pr360-warning {
                border-left: 3px solid #d0a33d;
                padding: 7px 10px;
                margin-bottom: 6px;
                overflow-wrap: anywhere;
            }

            @media (max-width: 1000px) {

                .pr360 .pr360-grid {
                    grid-template-columns:
                        repeat(2, minmax(0, 1fr));
                }
            }

            @media (max-width: 650px) {

                .pr360 .pr360-two {
                    grid-template-columns: 1fr;
                }

                .pr360 {
                    padding: 8px 0;
                }

                .pr360 .pr360-tabs button {
                    flex: 1 1 28%;
                }
            }
        `;

        document.head.appendChild(style);
    }

    const root = $("<div>")
        .addClass("pr360")
        .appendTo(page.main);

    let selectedCustomer = null;
    let overview = null;
    let currentTab = "Overview";

    let searchSequence = 0;
    let profileSequence = 0;
    let sectionSequence = 0;

    let searchPage = 1;
    let sectionPage = 1;
    let outstandingOnly = 0;

    const pageSize = 25;

    // PR CUSTOMER 360 AGING V1

    const AGING_API =
        "payment_recovery.customer360.aging.";

    function newAgingState() {

        return {
            report_date: frappe.datetime.get_today(),
            basis: "Due Date",
            payment_terms: 0,
            record_type: "All",
            page: 1,
            page_size: 25
        };
    }

    let agingState = newAgingState();


    function panel(parent, title) {

        const box = $("<div>")
            .addClass("pr360-panel")
            .appendTo(parent);

        if (title) {

            $("<h5>")
                .text(__(title))
                .appendTo(box);
        }

        return box;
    }

    function button(parent, label, handler, primary=false) {

        return $("<button>")
            .attr("type", "button")
            .addClass(
                primary
                    ? "btn btn-primary btn-sm"
                    : "btn btn-default btn-sm"
            )
            .text(__(label))
            .on("click", handler)
            .appendTo(parent);
    }

    function message(parent, value) {

        parent.empty();

        $("<div>")
            .addClass("text-muted")
            .css("padding", "18px 4px")
            .text(__(value))
            .appendTo(parent);
    }

    function valueOrDash(value) {

        return value === null ||
            value === undefined ||
            value === ""
                ? "—"
                : String(value);
    }

    function dateTime(value) {

        return valueOrDash(value)
            .replace("T", " ")
            .replace(/\.\d+$/, "");
    }

    function money(value, currency) {

        if (value === null ||
            value === undefined ||
            value === "") {

            return __("Not available");
        }

        return format_currency(
            Number(value),
            currency ||
                (overview ? overview.currency : undefined)
        );
    }

    function rpc(method, args, success, failure) {

        return frappe.call({
            method: API + method,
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

    function badge(parent, status) {

        const colors = {
            "Critical": "red",
            "High": "orange",
            "Warning": "yellow",
            "Review": "blue",
            "No Open Risk": "gray",
            "Within Limit": "green",
            "Not Configured": "gray",
            "Over Limit": "red",
            "On Hold": "red",
            "Active": "green",
            "Resolved": "green",
            "Open": "orange",
            "Completed": "green",
            "Broken Promise": "red",
            "Overdue": "red",
            "Credit": "blue",
            "Settled": "green",
            "Not Overdue": "green",
            "Due Date Unknown": "gray",
            "Reconciled": "green",
            "Buckets Reconciled": "green",
            "Review Required": "orange"
        };

        return $("<span>")
            .addClass(
                "indicator-pill " +
                (colors[status] || "gray")
            )
            .text(__(status || "Not available"))
            .appendTo(parent);
    }

    function detail(parent, label, value) {

        const row = $("<div>")
            .addClass("pr360-line")
            .appendTo(parent);

        $("<span>")
            .addClass("text-muted")
            .text(__(label))
            .appendTo(row);

        $("<strong>")
            .text(valueOrDash(value))
            .appendTo(row);
    }

    function metric(parent, label, value) {

        const box = panel(parent);

        $("<div>")
            .addClass("text-muted small")
            .text(__(label))
            .appendTo(box);

        $("<div>")
            .addClass("pr360-value")
            .text(value)
            .appendTo(box);
    }

    const selector = panel(
        root,
        "Select Customer"
    );

    const toolbar = $("<div>")
        .addClass("pr360-toolbar")
        .appendTo(selector);

    const searchInput = $("<input>")
        .addClass("form-control")
        .attr({
            placeholder: __(
                "Search customer name or ID"
            ),
            "aria-label": __("Search customers"),
            maxlength: 140
        })
        .css({
            flex: "1 1 240px",
            width: "auto"
        })
        .appendTo(toolbar);

    const disabledLabel = $("<label>")
        .css({
            display: "flex",
            gap: "7px",
            alignItems: "center",
            margin: "0 8px 7px"
        })
        .appendTo(toolbar);

    const includeDisabled = $("<input>")
        .attr("type", "checkbox")
        .css("min-height", "auto")
        .appendTo(disabledLabel);

    $("<span>")
        .text(__("Include disabled"))
        .appendTo(disabledLabel);

    button(
        toolbar,
        "Search",
        function() {

            searchPage = 1;

            loadSearch();
        },
        true
    );

    const searchResults = $("<div>")
        .addClass("pr360-search-results")
        .appendTo(selector);

    const profileRoot = $("<div>")
        .appendTo(root);

    function loadSearch() {

        const sequence = ++searchSequence;

        message(
            searchResults,
            "Searching customers..."
        );

        rpc(
            "search_customers",
            {
                search: String(
                    searchInput.val() || ""
                ).trim(),
                page: searchPage,
                page_size: 10,
                include_disabled:
                    includeDisabled.prop("checked")
                        ? 1 : 0
            },
            function(result) {

                if (sequence !== searchSequence) return;

                searchResults.empty();

                $("<div>")
                    .addClass("text-muted small")
                    .text(
                        result.total + " " +
                        __("matching customers")
                    )
                    .appendTo(searchResults);

                if (!result.records.length) {

                    message(
                        searchResults,
                        "No matching customers"
                    );

                    return;
                }

                result.records.forEach(row => {

                    const item = $("<div>")
                        .addClass("pr360-customer-row")
                        .appendTo(searchResults);

                    const identity = $("<div>")
                        .appendTo(item);

                    $("<strong>")
                        .text(row.customer_name)
                        .appendTo(identity);

                    $("<div>")
                        .addClass("text-muted small")
                        .text(
                            row.name +
                            (
                                row.disabled
                                    ? " · " + __("Disabled")
                                    : ""
                            )
                        )
                        .appendTo(identity);

                    button(
                        item,
                        "Open Profile",
                        () => selectCustomer(row.name)
                    );
                });

                pagination(
                    searchResults,
                    result,
                    function(number) {

                        searchPage = number;

                        loadSearch();
                    }
                );
            },
            function() {

                if (sequence === searchSequence) {

                    message(
                        searchResults,
                        "Customer search failed or access denied"
                    );
                }
            }
        );
    }

    function pagination(parent, result, callback) {

        const row = $("<div>")
            .css({
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: "10px",
                marginTop: "12px"
            })
            .appendTo(parent);

        button(
            row,
            "Previous",
            () => callback(result.page - 1)
        ).prop(
            "disabled",
            !result.has_previous
        );

        $("<span>")
            .addClass("text-muted small")
            .text(
                __("Page") + " " +
                result.page + " / " +
                Math.max(result.total_pages || 1, 1)
            )
            .appendTo(row);

        button(
            row,
            "Next",
            () => callback(result.page + 1)
        ).prop(
            "disabled",
            !result.has_next
        );
    }

    searchInput.on("keydown", function(event) {

        if (event.key === "Enter") {

            event.preventDefault();

            searchPage = 1;

            loadSearch();
        }
    });

    includeDisabled.on("change", function() {

        searchPage = 1;

        loadSearch();
    });

    function selectCustomer(customer, preserveTab=false) {

        const sequence = ++profileSequence;

        searchSequence++;
        sectionSequence++;

        selectedCustomer = customer;

        overview = null;

        if (!preserveTab) {

            currentTab = "Overview";

            sectionPage = 1;

            outstandingOnly = 0;

            agingState = newAgingState();
        }

        searchResults.empty();

        message(
            profileRoot,
            "Loading customer profile..."
        );

        rpc(
            "get_overview",
            {customer},
            function(result) {

                if (
                    sequence !== profileSequence ||
                    customer !== selectedCustomer
                ) return;

                overview = result;

                searchInput.val(
                    result.customer.customer_name
                );

                renderProfile();
            },
            function() {

                if (sequence === profileSequence) {

                    message(
                        profileRoot,
                        "Customer profile unavailable or access denied"
                    );
                }
            }
        );
    }

    const TABS = [
        "Overview",
        "Invoices",
        "Payments",
        "Orders",
        "Deliveries",
        "Commitments",
        "Follow-ups",
        "Allocations",
        "Risks",
        "Aging"
    ];

    function renderProfile() {

        profileRoot.empty();

        if (!overview) return;

        const customer = overview.customer;
        const financial = overview.financial;
        const policy = overview.policy;

        const header = panel(profileRoot);

        const head = $("<div>")
            .css({
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: "10px"
            })
            .appendTo(header);

        const identity = $("<div>")
            .appendTo(head);

        $("<h3>")
            .css("margin", "0 0 6px")
            .text(customer.customer_name)
            .appendTo(identity);

        $("<div>")
            .addClass("text-muted small")
            .text(
                overview.company +
                " · " + overview.currency +
                " · " + valueOrDash(
                    overview.classification.classification
                ) +
                (
                    customer.disabled
                        ? " · " + __("Disabled")
                        : ""
                )
            )
            .appendTo(identity);

        const actions = $("<div>")
            .css({
                display: "flex",
                alignItems: "center",
                gap: "8px",
                flexWrap: "wrap"
            })
            .appendTo(head);

        badge(
            actions,
            overview.risk.severity
        );

        badge(
            actions,
            policy.policy_status
        );

        button(
            actions,
            "Customer Master",
            () => frappe.set_route(
                "Form",
                "Customer",
                customer.name
            )
        );

        $("<div>")
            .addClass("text-muted small")
            .css("margin-top", "10px")
            .text(
                __("Calculated") +
                ": " +
                dateTime(overview.calculated_on) +
                " | " +
                __("Monitoring mode — sales blocking OFF")
            )
            .appendTo(header);

        const metrics = $("<div>")
            .addClass("pr360-grid")
            .appendTo(profileRoot);

        metric(
            metrics,
            "Net Receivables",
            money(financial.financial_outstanding)
        );

        metric(
            metrics,
            "Unbilled Sales Orders",
            money(financial.sales_order_exposure)
        );

        metric(
            metrics,
            "Total Credit Exposure",
            money(financial.total_credit_exposure)
        );

        metric(
            metrics,
            "Effective Approved Limit",
            policy.effective_approved_limit == null
                ? __("Not configured")
                : money(policy.effective_approved_limit)
        );

        const tabs = $("<div>")
            .addClass("pr360-tabs")
            .appendTo(profileRoot);

        TABS.forEach(label => {

            const item = button(
                tabs,
                label,
                function() {

                    sectionSequence++;

                    currentTab = label;

                    sectionPage = 1;

                    renderProfile();
                },
                currentTab === label
            );

            item.attr(
                "aria-pressed",
                String(currentTab === label)
            );
        });

        const content = $("<div>")
            .appendTo(profileRoot);

        if (currentTab === "Overview") {

            renderOverview(content);

        } else if (currentTab === "Aging") {

            renderAging(content);

        } else {

            renderSection(content);
        }
    }

    // PR AGING INTELLIGENCE UI V1

    const pr360RiskLabels = {
        OVERDUE_RECEIVABLES: "Overdue receivables",
        AGING_30_PLUS: "Receivables overdue 30+ days",
        AGING_60_PLUS: "Receivables overdue 60+ days",
        AGING_90_PLUS: "Receivables overdue 90+ days",
        UNALLOCATED_CREDIT: "Unallocated payment credit",
        ZERO_NET_OPEN_VOUCHERS: "Zero-net open vouchers",
        AGING_RECONCILIATION_MISMATCH: "Accounting reconciliation mismatch",
        POLICY_MISSING: "Missing credit policy",
        PAYMENT_TERMS_MISSING: "Missing payment terms",
        OVERDUE_SALES_ORDERS: "Overdue sales orders",
        BROKEN_PAYMENT_COMMITMENT: "Broken payment commitment",
        CREDIT_LIMIT_EXCEEDED: "Credit limit exceeded",
        CREDIT_LIMIT_REACHED: "Credit limit reached",
        NEAR_CREDIT_LIMIT: "Near credit limit",
        ACTIVE_CREDIT_HOLD: "Active credit hold",
        HOLD_REVIEW_DUE: "Credit hold review due",
        TEMPORARY_CREDIT_EXPIRING: "Temporary credit expiring",
        BALANCE_DIFFERENCE: "Balance discrepancy"
    };


    function pr360RiskTitle(code) {

        return __(
            pr360RiskLabels[code]
            || String(code || "")
                .replace(/_/g, " ")
        );
    }


    function renderOverview(parent) {

        const grid = $("<div>")
            .addClass("pr360-two")
            .appendTo(parent);

        const credit = panel(
            grid,
            "Credit Position"
        );

        const recovery = panel(
            grid,
            "Recovery Position"
        );

        const financial = overview.financial;

        const policy = overview.policy;

        const account = overview.recovery.record;

        [
            ["Financial Outstanding",
                money(financial.financial_outstanding)],
            ["Unbilled Sales Orders",
                money(financial.sales_order_exposure)],
            ["Unbilled Deliveries",
                money(financial.delivery_exposure)],
            ["Total Credit Exposure",
                money(financial.total_credit_exposure)],
            ["Native Credit Limit",
                policy.native_erpnext_limit > 0
                    ? money(policy.native_erpnext_limit)
                    : __("Not configured")],
            ["Permanent Approved Limit",
                money(policy.permanent_approved_limit)],
            ["Temporary Additional Limit",
                money(policy.temporary_additional_limit)],
            ["Available Policy Credit",
                money(policy.policy_available_credit)],
            ["Approved Credit Days",
                policy.approved_credit_days],
            ["Payment Terms", policy.payment_terms],
            ["Credit Hold",
                policy.credit_hold
                    ? __("On Hold") : __("Not Held")]
        ].forEach(item =>
            detail(credit, item[0], item[1])
        );

        if (!overview.recovery.accessible) {

            detail(
                recovery,
                "Recovery account",
                __("Access restricted")
            );

        } else if (!account) {

            detail(
                recovery,
                "Recovery account",
                __("Not configured")
            );

        } else {

            [
                ["Recovery Status", account.recovery_status],
                ["Recovery Officer", account.assigned_user],
                ["Priority", account.priority],
                ["Recovery Balance",
                    money(account.outstanding_balance)],
                ["Latest Recorded Payment",
                    money(account.last_payment_amount)],
                ["Latest Payment Date",
                    account.last_payment_date],
                ["Last Follow-up",
                    dateTime(account.last_followup_date)],
                ["Next Follow-up",
                    account.next_followup_date],
                ["Recorded Broken Promises",
                    account.broken_promises],
                ["Last Recovery Sync",
                    dateTime(account.last_sync)]
            ].forEach(item =>
                detail(recovery, item[0], item[1])
            );

            button(
                recovery,
                "Open Recovery Account",
                () => frappe.set_route(
                    "Form",
                    "Customer Recovery Account",
                    account.name
                )
            ).css("margin-top", "12px");
        }

        detail(
            recovery,
            "Visible Commitments",
            overview.commitments.visible_count
        );

        detail(
            recovery,
            "Visible Follow-ups",
            overview.followups.visible_count
        );

        $("<div>")
            .addClass("text-muted small")
            .css("margin-top", "10px")
            .text(
                overview.payment_matching_enabled
                    ? __("Payment matching enabled")
                    : __("Payment matching disabled; commitment statuses may require review.")
            )
            .appendTo(recovery);

        const financialGrid = $("<div>")
            .addClass("pr360-two")
            .appendTo(parent);

        const invoices = panel(
            financialGrid,
            "Visible Invoice Position"
        );

        const payments = panel(
            financialGrid,
            "Visible Payment History"
        );

        const invoiceSummary =
            overview.invoices.summary;

        if (invoiceSummary) {

            detail(
                invoices,
                "Submitted Invoices",
                invoiceSummary.visible_invoices
            );

            detail(
                invoices,
                "Outstanding Invoices",
                invoiceSummary.outstanding_invoices
            );

            detail(
                invoices,
                "Overdue Invoices",
                invoiceSummary.overdue_invoices
            );

            Object.entries(
                invoiceSummary.amounts_by_currency
            ).forEach(([currency, values]) => {

                detail(
                    invoices,
                    "Positive Outstanding (" +
                        currency + ")",
                    money(
                        values.positive_outstanding,
                        currency
                    )
                );

                detail(
                    invoices,
                    "Overdue Outstanding (" +
                        currency + ")",
                    money(
                        values.overdue_outstanding,
                        currency
                    )
                );

                detail(
                    invoices,
                    "Not Due (" + currency + ")",
                    money(
                        values.not_due_outstanding,
                        currency
                    )
                );

                detail(
                    invoices,
                    "Unknown Due Date (" +
                        currency + ")",
                    money(
                        values.unknown_due_date_outstanding,
                        currency
                    )
                );
            });

            $("<p>")
                .addClass("text-muted small")
                .css("margin-top", "10px")
                .text(__(
                    "Based on current invoice outstanding and invoice due dates, not the official installment-level aging report. Invoice balances can differ from net receivables."
                ))
                .appendTo(invoices);

        } else {

            message(
                invoices,
                "Invoice summary access restricted"
            );
        }

        const paymentSummary =
            overview.payments.summary;

        if (paymentSummary) {

            [
                ["Visible Payment Entries",
                    paymentSummary.visible_payment_entries],
                ["Receipt Entries",
                    paymentSummary.receipt_entries],
                ["Gross Recorded Receipts",
                    money(
                        paymentSummary.gross_receipts_base_currency
                    )],
                ["Latest Receipt",
                    money(
                        paymentSummary.latest_receipt_amount
                    )],
                ["Latest Receipt Date",
                    paymentSummary.latest_receipt_date]
            ].forEach(item =>
                detail(payments, item[0], item[1])
            );

            $("<p>")
                .addClass("text-muted small")
                .css("margin-top", "10px")
                .text(__(
                    "Gross submitted Receive Payment Entries, excluding opening and future entries. Not net collections."
                ))
                .appendTo(payments);

        } else {

            message(
                payments,
                "Payment summary access restricted"
            );
        }

        const riskPanel = panel(
            parent,
            "Current Risk Conditions"
        );

        if (!overview.risk.accessible) {

            message(
                riskPanel,
                "Risk Register access restricted"
            );

        } else if (!overview.risk.records.length) {

            message(
                riskPanel,
                "No visible open risk conditions"
            );

        } else {

            overview.risk.records.forEach(row => {

                const item = $("<div>")
                    .addClass("pr360-line")
                    .appendTo(riskPanel);

                const left = $("<div>")
                    .appendTo(item);

                $("<strong>")
                    .text(
                        pr360RiskTitle(row.risk_code)
                    )
                    .appendTo(left);

                $("<div>")
                    .addClass("text-muted small")
                    .text(row.risk_message)
                    .appendTo(left);

                if (
                    row.risk_amount !== null
                    && row.risk_amount !== undefined
                    && Number.isFinite(
                        Number(row.risk_amount)
                    )
                ) {

                    $("<div>")
                        .css({
                            fontSize: "13px",
                            fontWeight: "600",
                            marginTop: "5px"
                        })
                        .text(
                            __("Risk amount")
                            + ": "
                            + String(row.currency || "")
                            + " "
                            + Number(row.risk_amount)
                                .toLocaleString(
                                    "en-PK",
                                    {
                                        minimumFractionDigits: 2,
                                        maximumFractionDigits: 2
                                    }
                                )
                        )
                        .appendTo(left);
                }

                if (row.last_detected_on) {

                    $("<div>")
                        .addClass("text-muted small")
                        .text(
                            __("Last detected")
                            + ": "
                            + String(row.last_detected_on)
                                .replace("T", " ")
                                .replace(/\\.\\d+$/, "")
                        )
                        .appendTo(left);
                }

                badge(
                    $("<div>").appendTo(item),
                    row.severity
                );
            });
        }

        if ((policy.policy_warnings || []).length) {

            const warnings = panel(
                parent,
                "Policy Warnings"
            );

            policy.policy_warnings.forEach(value => {

                $("<div>")
                    .addClass("pr360-warning")
                    .text(value)
                    .appendTo(warnings);
            });
        }

        $("<p>")
            .addClass("text-muted small")
            .text(__(
                "Credit exposure figures use the company-level credit engine. Transaction lists and their summaries are restricted by native document permissions and may have a different scope."
            ))
            .appendTo(parent);
    }

    const SECTIONS = {
        "Invoices": {
            method: "get_invoices",
            doctype: "Sales Invoice",
            columns: [
                ["Invoice", "name", "link"],
                ["Posting Date", "posting_date"],
                ["Due Date", "due_date"],
                ["Status", "status", "badge"],
                ["Invoice Total", "grand_total", "money", "currency"],
                ["Outstanding", "outstanding_amount", "money", "party_account_currency"],
                ["Return", "is_return", "yesno"]
            ]
        },

        "Payments": {
            method: "get_payments",
            doctype: "Payment Entry",
            columns: [
                ["Payment", "name", "link"],
                ["Posting Date", "posting_date"],
                ["Type", "payment_type"],
                ["Payment Mode", "mode_of_payment"],
                ["Base Paid", "base_paid_amount", "money"],
                ["Base Received", "base_received_amount", "money"],
                ["Reference", "reference_no"],
                ["Status", "status"]
            ]
        },

        "Orders": {
            method: "get_orders",
            doctype: "Sales Order",
            columns: [
                ["Sales Order", "name", "link"],
                ["Order Date", "transaction_date"],
                ["Delivery Date", "delivery_date"],
                ["Status", "status"],
                ["Base Total", "base_grand_total", "money"],
                ["Billed", "per_billed", "percent"],
                ["Delivered", "per_delivered", "percent"]
            ]
        },

        "Deliveries": {
            method: "get_deliveries",
            doctype: "Delivery Note",
            columns: [
                ["Delivery Note", "name", "link"],
                ["Posting Date", "posting_date"],
                ["Status", "status"],
                ["Base Total", "base_grand_total", "money"],
                ["Billed", "per_billed", "percent"],
                ["Return", "is_return", "yesno"]
            ]
        },

        "Commitments": {
            method: "get_commitments",
            doctype: "Customer Payment Commitment",
            columns: [
                ["Commitment", "name", "link"],
                ["Recorded On", "commitment_datetime", "datetime"],
                ["Promised Date", "promised_date"],
                ["Promised", "promised_amount", "money"],
                ["Received", "received_amount", "money"],
                ["Remaining", "remaining_amount", "money"],
                ["Status", "commitment_status", "badge"],
                ["Remarks", "remarks"]
            ]
        },

        "Follow-ups": {
            method: "get_followups",
            doctype: "Payment Recovery Follow-up",
            columns: [
                ["Follow-up", "name", "link"],
                ["Date", "followup_datetime", "datetime"],
                ["Officer", "followup_by"],
                ["Method", "contact_method"],
                ["Outcome", "outcome"],
                ["Promised Amount", "promised_amount", "money"],
                ["Promised Date", "promised_date"],
                ["Next Follow-up", "next_followup_date"],
                ["Remarks", "remarks"]
            ]
        },

        "Allocations": {
            method: "get_allocations",
            doctype: "Recovery Payment Allocation",
            columns: [
                ["Allocation", "name", "link"],
                ["Commitment", "commitment"],
                ["Payment", "payment_entry"],
                ["Posting Date", "posting_date"],
                ["Allocated Amount", "allocated_amount", "money"],
                ["Status", "allocation_status"],
                ["Allocated On", "allocated_on", "datetime"]
            ]
        },

        "Risks": {
            method: "get_risks",
            doctype: "Credit Risk Register",
            columns: [
                ["Risk", "name", "link"],
                ["Severity", "severity", "badge"],
                // PR RISK TABLE POLISH V1
                ["Condition", "risk_code"],
                ["Description", "risk_message"],
                ["Risk Amount", "risk_amount", "money", "currency"],
                ["Exposure at Detection", "credit_exposure", "money", "currency"],
                ["Status", "risk_status", "badge"],
                ["Last Detected", "last_detected_on", "datetime"],
                ["Occurrences", "occurrence_count"]
            ]
        }
    };

    function renderTable(parent, config, records) {

        const responsive = $("<div>")
            .addClass("table-responsive")
            .appendTo(parent);

        const table = $("<table>")
            .addClass("table table-hover")
            .appendTo(responsive);

        const head = $("<tr>")
            .appendTo(
                $("<thead>").appendTo(table)
            );

        config.columns.forEach(column => {

            $("<th>")
                .toggleClass(
                    "pr360-number",
                    ["money", "percent"]
                        .includes(column[2])
                )
                .text(__(column[0]))
                .appendTo(head);
        });

        const body = $("<tbody>")
            .appendTo(table);

        records.forEach(record => {

            const row = $("<tr>")
                .appendTo(body);

            config.columns.forEach(column => {

                const value = record[column[1]];

                const type = column[2];

                const cell = $("<td>")
                    .appendTo(row);

                if (type === "link") {

                    $("<a>")
                        .attr("href", "#")
                        .text(valueOrDash(value))
                        .on("click", function(event) {

                            event.preventDefault();

                            frappe.set_route(
                                "Form",
                                config.doctype,
                                record.name
                            );
                        })
                        .appendTo(cell);

                } else if (type === "badge") {

                    badge(cell, value);

                } else if (type === "money") {

                    const currency = column[3]
                        ? record[column[3]]
                        : overview.currency;

                    cell.addClass("pr360-number")
                        .text(
                            currency
                                ? money(value, currency)
                                : valueOrDash(value) +
                                    " (currency unavailable)"
                        );

                } else if (type === "percent") {

                    cell.addClass("pr360-number")
                        .text(
                            value == null
                                ? "—"
                                : Number(value)
                                    .toFixed(2) + "%"
                        );

                } else if (type === "yesno") {

                    cell.text(
                        Number(value)
                            ? __("Yes") : __("No")
                    );

                } else if (type === "datetime") {

                    cell.text(dateTime(value));

                } else {

                    cell.text(valueOrDash(value));
                }
            });
        });
    }


    function agingRpc(method, args, success, failure) {

        return frappe.call({
            method: AGING_API + method,
            args: args,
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


    function agingField(parent, label) {

        const field = $("<div>")
            .css({
                display: "flex",
                flexDirection: "column",
                gap: "5px",
                minWidth: "140px"
            })
            .appendTo(parent);

        $("<span>")
            .addClass("text-muted small")
            .text(__(label))
            .appendTo(field);

        return field;
    }


    function agingSelect(
        parent, label, options, current
    ) {

        const field = agingField(parent, label);

        const input = $("<select>")
            .addClass("form-control")
            .attr("aria-label", __(label))
            .appendTo(field);

        options.forEach(option => {

            $("<option>")
                .val(String(option[0]))
                .text(__(option[1]))
                .appendTo(input);
        });

        input.val(String(current));

        return input;
    }


    function agingTable(parent, headings) {

        const wrapper = $("<div>")
            .addClass("table-responsive")
            .appendTo(parent);

        const table = $("<table>")
            .addClass("table table-hover")
            .appendTo(wrapper);

        const head = $("<tr>")
            .appendTo(
                $("<thead>").appendTo(table)
            );

        headings.forEach(item => {

            $("<th>")
                .toggleClass(
                    "pr360-number",
                    Boolean(item[1])
                )
                .text(__(item[0]))
                .appendTo(head);
        });

        return $("<tbody>").appendTo(table);
    }


    function agingCell(row, value, numeric=false) {

        return $("<td>")
            .toggleClass("pr360-number", numeric)
            .text(valueOrDash(value))
            .appendTo(row);
    }


    function drawAgingBuckets(parent, summary, currency) {

        const box = panel(parent, "Aging Distribution");

        const body = agingTable(box, [
            ["Aging Bucket"],
            ["Positive Outstanding", true],
            ["Credits", true],
            ["Net Balance", true]
        ]);

        summary.buckets.forEach(bucket => {

            const tr = $("<tr>").appendTo(body);

            agingCell(tr, __(bucket.label));

            agingCell(
                tr,
                money(bucket.positive, currency),
                true
            );

            agingCell(
                tr,
                money(bucket.credit, currency),
                true
            ).css(
                "color",
                bucket.credit < 0
                    ? "var(--green-600, #29966d)"
                    : "var(--text-color)"
            );

            agingCell(
                tr,
                money(bucket.net, currency),
                true
            );
        });

        const total = $("<tr>")
            .css({
                fontWeight: "650",
                background:
                    "var(--subtle-fg, var(--card-bg))"
            })
            .appendTo(body);

        agingCell(total, __("Total"));

        agingCell(
            total,
            money(summary.positive_outstanding, currency),
            true
        );

        agingCell(
            total,
            money(summary.negative_credit, currency),
            true
        );

        agingCell(
            total,
            money(summary.net_receivable, currency),
            true
        );
    }


    function drawAgingSummary(parent, data) {

        parent.empty();

        const s = data.summary;

        const currency = data.currency;

        const metrics = $("<div>")
            .addClass("pr360-grid")
            .appendTo(parent);

        metric(
            metrics,
            "Positive Outstanding",
            money(s.positive_outstanding, currency)
        );

        metric(
            metrics,
            "Available Credits",
            money(s.total_credit_amount, currency)
        );

        metric(
            metrics,
            "Net Receivable",
            money(s.net_receivable, currency)
        );

        metric(
            metrics,
            "Positive Overdue",
            money(s.positive_overdue, currency)
        );

        const grid = $("<div>")
            .addClass("pr360-two")
            .appendTo(parent);

        const overdue = panel(
            grid,
            "Overdue Position"
        );

        [
            ["Overdue Vouchers", s.overdue_voucher_count],
            ["Maximum Overdue Days", s.maximum_overdue_days],
            ["Oldest Overdue Date", s.oldest_overdue_date],
            ["Not Due", money(s.positive_not_due, currency)],
            ["Unknown Due Date",
                money(s.positive_unknown_due, currency)]
        ].forEach(item =>
            detail(overdue, item[0], item[1])
        );

        const credits = panel(
            grid,
            "Credit Breakdown"
        );

        [
            ["Payment Credits",
                money(s.payment_credit, currency)],
            ["Invoice Credits",
                money(s.invoice_credit, currency)],
            ["Journal Credits",
                money(s.journal_credit, currency)],
            ["Total Available Credits",
                money(s.total_credit_amount, currency)]
        ].forEach(item =>
            detail(credits, item[0], item[1])
        );

        $("<div>")
            .addClass("text-muted small")
            .css("margin-top", "10px")
            .text(__(
                "Negative outstanding vouchers. No automatic payment allocation is performed."
            ))
            .appendTo(credits);

        drawAgingBuckets(
            parent,
            s,
            currency
        );

        const status = panel(parent);

        badge(
            status,
            s.buckets_reconciled
                ? "Buckets Reconciled"
                : "Review Required"
        );

        $("<div>")
            .addClass("text-muted small")
            .css("margin-top", "8px")
            .text(
                __("Bucket difference") +
                ": " +
                money(s.bucket_difference, currency)
            )
            .appendTo(status);

        $("<div>")
            .addClass("text-muted small")
            .css("margin-top", "5px")
            .text(__(
                "Bucket reconciliation verifies the native report arithmetic. It does not independently confirm the General Ledger balance."
            ))
            .appendTo(status);

        $("<div>")
            .addClass("text-muted small")
            .css("margin-top", "5px")
            .text(
                __("Source") + ": " +
                data.source +
                " | " +
                __("Report date") + ": " +
                data.report_date +
                " | " +
                __("Calculated") + ": " +
                dateTime(data.calculated_on)
            )
            .appendTo(status);
    }


    function drawAgingRecords(parent, data) {

        parent.empty();

        $("<div>")
            .addClass("text-muted small")
            .css("margin-bottom", "10px")
            .text(
                data.total + " " +
                __("matching report rows")
            )
            .appendTo(parent);

        if (data.records.length) {

            const body = agingTable(parent, [
                ["Voucher"],
                ["Voucher Type"],
                ["Posting Date"],
                ["Due Date"],
                ["Overdue Days", true],
                ["Outstanding", true],
                ["Classification"],
                ["Status"]
            ]);

            const allowedTypes = [
                "Sales Invoice",
                "Payment Entry",
                "Journal Entry"
            ];

            data.records.forEach(record => {

                const row = $("<tr>")
                    .appendTo(body);

                const voucher = $("<td>")
                    .appendTo(row);

                if (allowedTypes.includes(
                    record.voucher_type
                )) {

                    $("<a>")
                        .attr("href", "#")
                        .text(record.voucher_no)
                        .on("click", function(event) {

                            event.preventDefault();

                            frappe.set_route(
                                "Form",
                                record.voucher_type,
                                record.voucher_no
                            );
                        })
                        .appendTo(voucher);

                } else {

                    voucher.text(
                        valueOrDash(record.voucher_no)
                    );
                }

                agingCell(row, record.voucher_type);

                agingCell(row, record.posting_date);

                agingCell(row, record.due_date);

                const days = agingCell(
                    row,
                    record.days_past_due,
                    true
                );

                if (record.is_overdue) {

                    days.css({
                        color:
                            "var(--red-600, #c84949)",
                        fontWeight: "650"
                    });
                }

                agingCell(
                    row,
                    money(
                        record.outstanding,
                        record.currency
                    ),
                    true
                );

                agingCell(row, record.classification);

                const status = $("<td>")
                    .appendTo(row);

                badge(
                    status,
                    record.outstanding < 0
                        ? "Credit"
                        : record.is_overdue
                            ? "Overdue"
                            : record.outstanding === 0
                                ? "Settled"
                                : record.due_date
                                    ? "Not Overdue"
                                    : "Due Date Unknown"
                );
            });

        } else {

            $("<p>")
                .addClass("text-muted")
                .text(__("No records on this page"))
                .appendTo(parent);
        }

        const totals = $("<div>")
            .css("margin-top", "12px")
            .appendTo(parent);

        detail(
            totals,
            "Filtered Positive Outstanding",
            money(
                data.filtered_summary.positive_outstanding,
                data.currency
            )
        );

        detail(
            totals,
            "Filtered Credits",
            money(
                data.filtered_summary.total_credit_amount,
                data.currency
            )
        );

        detail(
            totals,
            "Filtered Net Balance",
            money(
                data.filtered_summary.net_receivable,
                data.currency
            )
        );

        pagination(
            parent,
            data,
            function(number) {

                agingState.page = number;

                renderProfile();
            }
        );
    }


    function renderAging(parent) {

        const customer = selectedCustomer;

        const sequence = ++sectionSequence;

        function active() {

            return (
                sequence === sectionSequence
                && selectedCustomer === customer
                && currentTab === "Aging"
            );
        }

        const filters = panel(
            parent,
            "Receivable Aging"
        );

        const toolbar = $("<div>")
            .addClass("pr360-toolbar")
            .appendTo(filters);

        const dateField = agingField(
            toolbar,
            "Report Date"
        );

        const reportDate = $("<input>")
            .addClass("form-control")
            .attr({
                type: "date",
                max: frappe.datetime.get_today(),
                "aria-label": __("Report date")
            })
            .val(agingState.report_date)
            .appendTo(dateField);

        const basis = agingSelect(
            toolbar,
            "Aging Basis",
            [
                ["Due Date", "Due Date"],
                ["Posting Date", "Posting Date"]
            ],
            agingState.basis
        );

        const terms = agingSelect(
            toolbar,
            "Calculation Mode",
            [
                [0, "Invoice Level"],
                [1, "Payment Terms"]
            ],
            agingState.payment_terms
        );

        button(
            toolbar,
            "Apply Filters",
            function() {

                const value = reportDate.val();

                if (
                    !value ||
                    value > frappe.datetime.get_today()
                ) {

                    frappe.msgprint(
                        __("Select a valid report date.")
                    );

                    return;
                }

                agingState.report_date = value;

                agingState.basis = basis.val();

                agingState.payment_terms = Number(
                    terms.val()
                );

                agingState.page = 1;

                renderProfile();
            },
            true
        );

        $("<p>")
            .addClass("text-muted small")
            .css("margin-top", "12px")
            .text(__(
                "Historical results use current ledger reconciliation state with the selected posting-date cutoff. Payment terms mode uses native ERPNext calculations."
            ))
            .appendTo(filters);

        const summaryRoot = $("<div>")
            .appendTo(parent);

        const recordsPanel = panel(
            parent,
            "Outstanding Vouchers and Credits"
        );

        const recordToolbar = $("<div>")
            .addClass("pr360-toolbar")
            .css("margin-bottom", "12px")
            .appendTo(recordsPanel);

        const recordType = agingSelect(
            recordToolbar,
            "Voucher Filter",
            [
                ["All", "All Vouchers"],
                ["Receivables", "Positive Outstanding"],
                ["Overdue", "Overdue Only"],
                ["Credits", "Credits Only"]
            ],
            agingState.record_type
        );

        const pageSizeInput = agingSelect(
            recordToolbar,
            "Rows Per Page",
            [
                [10, "10"],
                [25, "25"],
                [50, "50"],
                [100, "100"]
            ],
            agingState.page_size
        );

        recordType.on("change", function() {

            agingState.record_type = $(this).val();

            agingState.page = 1;

            renderProfile();
        });

        pageSizeInput.on("change", function() {

            agingState.page_size = Number(
                $(this).val()
            );

            agingState.page = 1;

            renderProfile();
        });

        const recordsRoot = $("<div>")
            .appendTo(recordsPanel);

        const args = {
            customer: customer,
            report_date: agingState.report_date,
            basis: agingState.basis,
            payment_terms: agingState.payment_terms
        };

        message(
            summaryRoot,
            "Calculating receivable aging..."
        );

        message(
            recordsRoot,
            "Loading outstanding vouchers..."
        );

        agingRpc(
            "get_aging_summary",
            args,
            function(result) {

                if (!active()) return;

                drawAgingSummary(
                    summaryRoot,
                    result
                );
            },
            function() {

                if (!active()) return;

                message(
                    summaryRoot,
                    "Aging unavailable: report permissions or accounting compatibility require review."
                );
            }
        );

        agingRpc(
            "get_aging_records",
            {
                ...args,
                record_type: agingState.record_type,
                page: agingState.page,
                page_size: agingState.page_size
            },
            function(result) {

                if (!active()) return;

                drawAgingRecords(
                    recordsRoot,
                    result
                );
            },
            function() {

                if (!active()) return;

                message(
                    recordsRoot,
                    "Voucher records unavailable or access denied."
                );
            }
        );

        // This is only UI visibility.
        // Backend independently authorizes Administrator.

        if (frappe.session.user === "Administrator") {

            const reconciliation = panel(
                parent,
                "Accounting Reconciliation"
            );

            const resultRoot = $("<div>")
                .appendTo(reconciliation);

            button(
                reconciliation,
                "Verify Against Payment Ledger and GL",
                function() {

                    message(
                        resultRoot,
                        "Reconciling accounting balances..."
                    );

                    agingRpc(
                        "get_aging_reconciliation",
                        args,
                        function(result) {

                            if (!active()) return;

                            resultRoot.empty();

                            const r = result.reconciliation;

                            [
                                ["Native Accounts Receivable",
                                    r.native_receivable],
                                ["Payment Ledger",
                                    r.payment_ledger],
                                ["General Ledger",
                                    r.general_ledger],
                                ["AR minus Payment Ledger",
                                    r.native_minus_ple],
                                ["Payment Ledger minus GL",
                                    r.ple_minus_gl]
                            ].forEach(item =>

                                detail(
                                    resultRoot,
                                    item[0],
                                    money(
                                        item[1],
                                        result.currency
                                    )
                                )
                            );

                            badge(
                                resultRoot,
                                r.reconciled
                                    ? "Reconciled"
                                    : "Review Required"
                            ).css("margin", "12px 0");
                        },
                        function() {

                            if (!active()) return;

                            message(
                                resultRoot,
                                "Accounting reconciliation unavailable."
                            );
                        }
                    );
                }
            );
        }
    }


    function renderSection(parent) {

        const tab = currentTab;

        const customer = selectedCustomer;

        const config = SECTIONS[tab];

        if (!config) return;

        const section = panel(parent, tab);

        if (tab === "Invoices") {

            const label = $("<label>")
                .css({
                    display: "flex",
                    alignItems: "center",
                    gap: "8px",
                    marginBottom: "12px"
                })
                .appendTo(section);

            $("<input>")
                .attr("type", "checkbox")
                .prop(
                    "checked",
                    Boolean(outstandingOnly)
                )
                .css("min-height", "auto")
                .on("change", function() {

                    outstandingOnly =
                        $(this).prop("checked") ? 1 : 0;

                    sectionPage = 1;

                    renderProfile();
                })
                .appendTo(label);

            $("<span>")
                .text(__("Outstanding invoices only"))
                .appendTo(label);
        }

        const body = $("<div>")
            .appendTo(section);

        const sequence = ++sectionSequence;

        const args = {
            customer,
            page: sectionPage,
            page_size: pageSize
        };

        if (tab === "Invoices") {

            args.outstanding_only =
                outstandingOnly;
        }

        message(body, "Loading records...");

        rpc(
            config.method,
            args,
            function(result) {

                if (
                    sequence !== sectionSequence ||
                    customer !== selectedCustomer ||
                    tab !== currentTab
                ) return;

                body.empty();

                if (result.accessible === false) {

                    message(
                        body,
                        "Access restricted by native ERPNext permissions"
                    );

                    return;
                }

                $("<p>")
                    .addClass("text-muted small")
                    .text(
                        result.total + " " +
                        __("visible records")
                    )
                    .appendTo(body);

                if (!result.records.length) {

                    $("<p>")
                        .addClass("text-muted")
                        .text(__("No records on this page"))
                        .appendTo(body);

                } else {

                    // PR RISK DISPLAY FORMATTING V1

                    let displayConfig = config;

                    let displayRecords = result.records;

                    if (tab === "Risks") {

                        displayConfig = {
                            ...config,
                            columns: config.columns.map(
                                column =>
                                    column[1] === "risk_amount"
                                        ? [
                                            "Risk Amount",
                                            "risk_amount_display"
                                        ]
                                        : column
                            )
                        };

                        displayRecords = result.records.map(
                            row => ({
                                ...row,

                                risk_code: pr360RiskTitle(
                                    row.risk_code
                                ),

                                risk_amount_display: (
                                    row.risk_amount === null
                                    || row.risk_amount === undefined
                                    || row.risk_amount === ""
                                    || !Number.isFinite(
                                        Number(row.risk_amount)
                                    )
                                )
                                    ? "—"
                                    : money(
                                        row.risk_amount,
                                        row.currency
                                    )
                            })
                        );
                    }

                    renderTable(
                        body,
                        displayConfig,
                        displayRecords
                    );
                }

                pagination(
                    body,
                    result,
                    function(number) {

                        sectionPage = number;

                        renderProfile();
                    }
                );
            },
            function() {

                if (
                    sequence === sectionSequence &&
                    customer === selectedCustomer &&
                    tab === currentTab
                ) {

                    message(
                        body,
                        "Section could not be loaded or access denied"
                    );
                }
            }
        );
    }

    page.set_primary_action(
        __("Refresh"),
        function() {

            if (selectedCustomer) {

                selectCustomer(
                    selectedCustomer,
                    true
                );

            } else {

                loadSearch();
            }
        },
        "refresh"
    );

    page.add_inner_button(
        __("Credit Management"),
        () => frappe.set_route(
            "credit-management-center"
        )
    );

    page.add_inner_button(
        __("Recovery Center"),
        () => frappe.set_route(
            "payment-recovery-center"
        )
    );

    wrapper.pr360_reload = function() {

        const options = frappe.route_options || {};

        const incoming = options.customer;

        if (incoming && typeof incoming === "string") {

            delete options.customer;

            selectCustomer(incoming);

        } else if (selectedCustomer) {

            selectCustomer(
                selectedCustomer,
                true
            );

        } else {

            loadSearch();
        }
    };

    message(
        profileRoot,
        "Search and select a customer to open the complete profile."
    );
};

frappe.pages["customer-360"].on_page_show = function(wrapper) {

    if (wrapper.pr360_reload) {

        wrapper.pr360_reload();
    }
};
