frappe.pages["advanced-recovery-center"].on_page_load = function(wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Advanced Recovery Center"),
        single_column: true
    });

    const BASE = "payment_recovery.commitments.";
    const API = BASE + "center.";

    const root = $("<div>")
        .addClass("pr-advanced")
        .appendTo(page.main);

    if (!document.getElementById("pr-advanced-css")) {

        $("<style>", {
            id: "pr-advanced-css"
        }).text(`
            .pr-advanced {
                padding: 14px 0 25px;
                font-size: 13px;
            }

            .pr-advanced .pra-grid {
                display: grid;
                grid-template-columns:
                    repeat(auto-fit,minmax(210px,1fr));
                gap: 12px;
                margin: 16px 0;
            }

            .pr-advanced .pra-metric {
                padding: 16px;
                border: 1px solid var(--border-color);
                background: var(--card-bg);
                border-radius: 10px;
            }

            .pr-advanced .pra-value {
                font-size: 22px;
                font-weight: 650;
                margin-top: 7px;
                overflow-wrap: anywhere;
            }

            .pr-advanced .pra-controls {
                display: flex;
                flex-wrap: wrap;
                align-items: center;
                gap: 8px;
                margin: 12px 0;
            }

            .pr-advanced .pra-controls select,
            .pr-advanced .pra-controls input {
                max-width: 300px;
                border: 1px solid var(--border-color);
                background: var(--card-bg);
                min-height: 34px;
                border-radius: 6px;
            }

            .pr-advanced .pra-table {
                overflow-x: auto;
                border: 1px solid var(--border-color);
                border-radius: 9px;
            }

            .pr-advanced table {
                margin-bottom: 0;
                font-size: 12px;
            }

            .pr-advanced table th,
            .pr-advanced table td {
                padding: 12px 10px;
                vertical-align: middle;
                white-space: nowrap;
            }

            .pr-advanced .pra-pagination {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-top: 12px;
            }

            .pr-advanced .pra-empty {
                padding: 30px 10px;
                text-align: center;
                color: var(--text-muted);
            }
        `).appendTo(document.head);
    }

    const state = {
        tab: "Commitments",
        account: "",
        status: "",
        search: "",
        page: 1,
        context: null,
        sequence: 0
    };

    const info = $("<div>").appendTo(root);

    const summary = $("<div>")
        .addClass("pra-grid")
        .appendTo(root);

    const tabs = $("<div>")
        .addClass("pra-controls")
        .appendTo(root);

    const controls = $("<div>")
        .addClass("pra-controls")
        .appendTo(root);

    const content = $("<div>").appendTo(root);

    const pagination = $("<div>")
        .addClass("pra-pagination")
        .appendTo(root);

    function rpc(method, args={}, type="GET") {

        return new Promise((resolve, reject) => {

            frappe.call({

                method,

                args,

                type,

                freeze: type === "POST",

                callback(r) {

                    if (r.exc) reject(r);

                    else resolve(r.message);
                },

                error(r) {
                    reject(r);
                }
            });
        });
    }

    function button(parent, label, fn, primary=false) {

        return $("<button>")
            .attr("type", "button")
            .addClass(
                primary
                    ? "btn btn-primary btn-sm"
                    : "btn btn-default btn-sm"
            )
            .text(__(label))
            .on("click", fn)
            .appendTo(parent);
    }

    function money(value) {

        return format_currency(
            Number(value || 0),
            state.context.currency
        );
    }

    function enabled(feature) {

        return Boolean(
            state.context.system_enabled
            && !state.context.legacy_matching
            && state.context.features
                .enable_advanced_commitments
            && state.context.features[feature]
        );
    }

    function scope() {

        return state.account
            ? {recovery_account: state.account}
            : {};
    }

    function value(v) {

        return v === null ||
            v === undefined ||
            v === ""
            ? "—"
            : String(v);
    }

    function notify(message) {

        frappe.show_alert({
            message: __(message),
            indicator: "green"
        });
    }

    function errorMessage() {

        frappe.show_alert({
            message: __("Recovery operation failed. Review the server response."),
            indicator: "red"
        });
    }

    function field(name, label, type, options, required=0) {

        const result = {
            fieldname: name,
            label: __(label),
            fieldtype: type,
            reqd: required
        };

        if (options !== undefined) {
            result.options = options;
        }

        return result;
    }

    function dialog(title, fields, action, callback) {

        const d = new frappe.ui.Dialog({

            title: __(title),

            fields,

            primary_action_label: __(action),

            async primary_action(values) {

                const btn = d.get_primary_btn();

                btn.prop("disabled", true);

                try {

                    await callback(values, d);

                } catch (error) {

                    errorMessage();

                } finally {

                    btn.prop("disabled", false);
                }
            }
        });

        d.show();

        return d;
    }

    function renderPreview(parent, data) {
        if (data === null || typeof data !== "object") {
            $("<span>").text(value(data)).appendTo(parent);
            return;
        }
        if (Array.isArray(data) && data.length && data.every(
            item => item && typeof item === "object" && !Array.isArray(item)
            && Object.values(item).every(v => v === null || typeof v !== "object")
        )) {
            const keys = [...new Set(data.flatMap(Object.keys))];
            const table = $("<table>").addClass("table table-bordered table-sm").appendTo(parent);
            const header = $("<tr>").appendTo($("<thead>").appendTo(table));
            keys.forEach(k => $("<th>").text(k.replace(/_/g," ")).appendTo(header));
            const body = $("<tbody>").appendTo(table);
            data.forEach(row => {
                const tr = $("<tr>").appendTo(body);
                keys.forEach(k => $("<td>").text(value(row[k])).appendTo(tr));
            });
            return;
        }
        const table = $("<table>").addClass("table table-bordered table-sm").appendTo(parent);
        Object.entries(data).forEach(([key,item]) => {
            const tr = $("<tr>").appendTo(table);
            $("<th>").css({width:"30%",verticalAlign:"top"}).text(key.replace(/_/g," ")).appendTo(tr);
            renderPreview($("<td>").appendTo(tr),item);
        });
    }

    function previewDialog(title, result, submit) {

        const d = new frappe.ui.Dialog({

            title: __(title),

            size: "large",

            fields: [{
                fieldname: "preview",
                fieldtype: "HTML"
            }],

            primary_action_label: __("Confirm"),

            async primary_action() {

                const btn = d.get_primary_btn();

                btn.prop("disabled", true);

                try {

                    const outcome = await submit();

                    d.hide();

                    if (outcome && ["NO_ALLOCATION","REVIEW_REQUIRED","WAITING_FOR_ELIGIBLE_COMMITMENTS","INACTIVE"].includes(outcome.status)) {
                        showDetails(outcome);
                    } else {
                        notify("Operation completed");
                    }

                    await reload();

                } catch (error) {

                    errorMessage();

                } finally {

                    btn.prop("disabled", false);
                }
            }
        });

        const previewRoot = $("<div>").css({
            maxHeight:"480px", overflow:"auto"
        }).appendTo(d.fields_dict.preview.$wrapper);
        renderPreview(previewRoot, result);

        d.show();
    }

    function showDetails(result) {

        const d = new frappe.ui.Dialog({

            title: __("Recovery Record Details"),

            size: "large",

            fields: [{
                fieldname: "details",
                fieldtype: "HTML"
            }]
        });

        const parent =
            d.fields_dict.details.$wrapper;

        Object.entries(result).forEach(
            ([key, item]) => {

                $("<strong>")
                    .text(
                        key.replace(/_/g, " ")
                    )
                    .appendTo(parent);

                let display = item;

                if (
                    typeof item === "string"
                    && (
                        item.startsWith("{")
                        || item.startsWith("[")
                    )
                ) {
                    try {
                        display = JSON.stringify(
                            JSON.parse(item),
                            null,
                            2
                        );
                    } catch (_) {}
                }

                $("<div>")
                    .css({
                        whiteSpace: "pre-wrap",
                        overflowWrap: "anywhere",
                        marginBottom: "10px"
                    })
                    .text(value(display))
                    .appendTo(parent);
            }
        );

        d.show();
    }

    async function loadSummary() {

        const result = await rpc(
            API + "get_summary",
            scope()
        );

        summary.empty();

        [
            [
                "Active Commitments",
                result.active_commitments
            ],
            [
                "Remaining Commitments",
                money(result.committed_remaining)
            ],
            [
                "Due Today",
                money(result.due_today)
            ],
            [
                "Overdue",
                money(result.overdue)
            ],
            [
                "Active Agreements",
                result.active_agreements
            ],
            [
                "Pending Approvals",
                result.pending_agreement_approvals
                + result.pending_lifecycle_approvals
            ],
            [
                "Active Instructions",
                result.active_instructions
            ],
            [
                "Expired-period Agreements",
                result.closure_candidates
            ],
            ["Open Financial Reviews", result.open_reviews || 0]
        ].forEach(([label, amount]) => {

            const card = $("<div>")
                .addClass("pra-metric")
                .appendTo(summary);

            $("<div>")
                .addClass("text-muted")
                .text(__(label))
                .appendTo(card);

            $("<div>")
                .addClass("pra-value")
                .text(amount)
                .appendTo(card);
        });
    }

    const statusOptions = {
        Reviews: ["Open", "Acknowledged"],

        Commitments: [
            "Upcoming",
            "Due Today",
            "Partially Paid",
            "Broken Promise",
            "Partially Paid - Overdue",
            "Completed",
            "Cancelled",
            "Superseded"
        ],

        Agreements: [
            "Pending Approval",
            "Approved",
            "Active",
            "Suspended",
            "Rejected",
            "Cancelled",
            "Completed",
            "Expired"
        ],

        Allocations: [
            "Active",
            "Reversed"
        ],

        Instructions: [
            "Active",
            "Revoked"
        ],

        Approvals: [
            "Pending Approval",
            "Applied",
            "Rejected",
            "Withdrawn"
        ]
    };

    const columns = {
        Reviews: [
            ["customer", "Customer"],
            ["operation", "Operation"],
            ["reference_name", "Reference"],
            ["review_message", "Review"],
            ["suggested_action", "Suggested Action"],
            ["occurrences", "Occurrences"],
            ["last_seen", "Last Seen"],
            ["review_status", "Status"]
        ],

        Commitments: [
            ["customer", "Customer"],
            ["commitment_title", "Commitment"],
            ["purpose_code", "Purpose"],
            ["commitment_type", "Type"],
            ["promised_date", "Due Date"],
            ["promised_amount", "Promised", true],
            ["received_amount", "Received", true],
            ["remaining_amount", "Remaining", true],
            ["commitment_status", "Live Status"]
        ],

        Agreements: [
            ["customer", "Customer"],
            ["agreement_title", "Agreement"],
            ["agreement_model", "Model"],
            ["frequency", "Frequency"],
            ["installment_amount", "Installment", true],
            ["scheduled_installments", "Scheduled"],
            ["generated_installments", "Generated"],
            ["end_date", "End Date"],
            ["agreement_status", "Status"]
        ],

        Allocations: [
            ["customer", "Customer"],
            ["payment_entry", "Payment"],
            ["commitment", "Commitment"],
            ["allocated_amount", "Allocated", true],
            ["allocation_source", "Source"],
            ["posting_date", "Payment Date"],
            ["allocation_status", "Status"]
        ],

        Instructions: [
            ["customer", "Customer"],
            ["payment_entry", "Payment"],
            ["purpose_code", "Purpose"],
            ["confirmed_amount", "Confirmed", true],
            ["confirmed_by", "Confirmed By"],
            ["instruction_status", "Status"]
        ],

        Approvals: [
            ["customer", "Customer"],
            ["requested_action", "Action"],
            ["reference_name", "Reference"],
            ["requested_by", "Requested By"],
            ["requested_on", "Requested On"],
            ["request_status", "Status"]
        ]
    };

    function renderTabs() {

        tabs.empty();

        ["Commitments","Agreements","Allocations","Instructions","Approvals","Reviews"].forEach(tab => {

            button(tabs, tab, () => {

                state.tab = tab;

                state.page = 1;

                state.status = "";

                renderTabs();

                renderControls();

                loadRows().catch(errorMessage);

            }, state.tab === tab);
        });
    }

    function renderControls() {

        controls.empty();

        const account = $("<select>")
            .addClass("form-control")
            .appendTo(controls);

        $("<option>")
            .val("")
            .text(__("All permitted customers"))
            .appendTo(account);

        state.context.accounts.forEach(row => {

            $("<option>")
                .val(row.name)
                .text(
                    row.customer_name
                    + " (" + row.customer + ")"
                )
                .appendTo(account);
        });

        account.val(state.account);

        account.on("change", async function() {

            state.account = $(this).val();

            state.page = 1;

            await reload();
        });

        const status = $("<select>")
            .addClass("form-control")
            .appendTo(controls);

        $("<option>")
            .val("")
            .text(__("All statuses"))
            .appendTo(status);

        statusOptions[state.tab].forEach(item => {

            $("<option>")
                .val(item)
                .text(__(item))
                .appendTo(status);
        });

        status.val(state.status);

        status.on("change", function() {

            state.status = $(this).val();

            state.page = 1;

            loadRows().catch(errorMessage);
        });

        const search = $("<input>")
            .attr({
                type: "search",
                placeholder: __("Customer or record ID")
            })
            .addClass("form-control")
            .val(state.search)
            .appendTo(controls);

        let timer;

        search.on("input", function() {

            clearTimeout(timer);

            state.search = $(this).val();

            state.page = 1;

            timer = setTimeout(
                () => loadRows().catch(errorMessage),
                300
            );
        });

        if (
            state.tab === "Commitments"
            && enabled("enable_advanced_commitments")
            && state.context.permissions.create
        ) {

            button(
                controls,
                "New Commitment",
                newCommitment,
                true
            );
        }

        const permissions =
            state.context.permissions;

        if (
            state.tab === "Agreements"
            && permissions.create
            && enabled("enable_recurring_commitments")
        ) {

            button(
                controls,
                "New Agreement",
                newAgreement,
                true
            );
        }

        if (
            state.tab === "Allocations"
            && permissions.approve
            && enabled("enable_purpose_matching")
        ) {

            button(
                controls,
                "Allocate Payment",
                () => manualAllocation(),
                true
            );

            if (enabled("enable_auto_invoice_matching")) {

                button(
                    controls,
                    "Match Invoice Payment",
                    invoiceMatching
                );
            }

            button(
                controls,
                "Reconcile Payment",
                reconcilePayment
            );
        }

        if (
            state.tab === "Instructions"
            && permissions.approve
            && enabled("enable_purpose_matching")
            && enabled("enable_payment_instructions")
        ) {

            button(
                controls,
                "Confirm Payment Purpose",
                newInstruction,
                true
            );
        }


        if (state.tab === "Reviews" && permissions.approve
            && enabled("enable_financial_review")) {
            button(controls, "Scan Selected Customer", async () => {
                if (!state.account) {
                    frappe.msgprint(__("Select a recovery account first."));
                    return;
                }
                try {
                    const result = await rpc(BASE + "review.scan",
                        {recovery_account:state.account},"POST");
                    showDetails(result);
                    await reload();
                } catch (error) { errorMessage(); }
            }, true);
        }

        if (state.tab === "Reviews") {
            $("<div>").addClass("text-muted small")
                .text(__("Reviews are findings from the last scan. Acknowledgement does not reconcile a payment or close an agreement."))
                .appendTo(controls);
        }
    }

    function accountField() {

        const mapping = {};

        const options = state.context.accounts
            .filter(row =>
                row.recovery_status === "Active"
            )
            .map(row => {

                const label = row.customer_name
                    + " [" + row.name + "]";

                mapping[label] = row.name;

                return label;
            });

        return {
            mapping,
            definition: field(
                "account",
                "Recovery Account",
                "Select",
                options.join("\n"),
                1
            )
        };
    }

    function newCommitment() {

        const accounts = accountField();

        dialog(

            "Create Advanced Commitment",

            [
                accounts.definition,

                field(
                    "commitment_title",
                    "Commitment Title",
                    "Data",
                    undefined,
                    1
                ),

                field(
                    "purpose_code",
                    "Payment Purpose",
                    "Select",
                    [
                        "GENERAL_RECOVERY",
                        "SPECIFIC_INVOICE",
                        "OPENING_BALANCE",
                        "SPECIAL_SETTLEMENT",
                        "OTHER"
                    ].join("\n"),
                    1
                ),

                field(
                    "promised_amount",
                    "Promised Amount",
                    "Currency",
                    undefined,
                    1
                ),

                field(
                    "promised_date",
                    "Promised Date",
                    "Date",
                    undefined,
                    1
                ),

                field(
                    "purpose_invoice",
                    "Specific Invoice",
                    "Link",
                    "Sales Invoice"
                ),

                field(
                    "purpose_description",
                    "Purpose Description",
                    "Small Text"
                ),

                field(
                    "remarks",
                    "Remarks",
                    "Small Text"
                )
            ],

            "Preview",

            async (values, d) => {

                const args = {
                    ...values,
                    recovery_account:
                        accounts.mapping[values.account]
                };

                delete args.account;

                const preview = await rpc(
                    BASE + "api.preview_commitment",
                    args,
                    "POST"
                );

                d.hide();

                previewDialog(
                    "Commitment Financial Preview",
                    preview,
                    () => rpc(
                        BASE + "api.create_commitment",
                        args,
                        "POST"
                    )
                );
            }
        );
    }

    function lifecycleRequest(row, action, explicitDoctype=null) {

        const fields = [];

        if (action === "Reschedule Commitment") {

            fields.push(
                field(
                    "promised_date",
                    "New Promised Date",
                    "Date",
                    undefined,
                    1
                )
            );
        }

        if (action === "Revise Commitment") {

            fields.push(
                field(
                    "promised_amount",
                    "Revised Amount",
                    "Currency",
                    undefined,
                    1
                )
            );
        }

        fields.push(
            field(
                "reason",
                "Request Reason",
                "Small Text",
                undefined,
                1
            )
        );

        const doctype = explicitDoctype || (state.tab === "Agreements"
            ? "Recurring Payment Agreement"
            : "Customer Payment Commitment");

        dialog(

            action,

            fields,

            "Preview Request",

            async (values, d) => {

                const changes = {...values};

                delete changes.reason;

                const args = {

                    reference_doctype: doctype,

                    reference_name: row.name,

                    action,

                    changes: JSON.stringify(changes)
                };

                const preview = await rpc(
                    BASE + "lifecycle.preview_request",
                    args,
                    "POST"
                );

                d.hide();

                previewDialog(

                    "Lifecycle Request Preview",

                    preview,

                    () => rpc(

                        BASE + "lifecycle.create_request",

                        {
                            ...args,
                            reason: values.reason,
                            expected_fingerprint:
                                preview.reference_fingerprint
                        },

                        "POST"
                    )
                );
            }
        );
    }

    function reviewLifecycle(row, decision) {

        dialog(

            decision + " Lifecycle Request",

            [
                field(
                    "reason",
                    "Decision Reason",
                    "Small Text",
                    undefined,
                    1
                )
            ],

            "Confirm Decision",

            async (values, d) => {

                const result = await rpc(

                    BASE + "lifecycle.review_request",

                    {

                        request: row.name,

                        decision,

                        reason: values.reason,

                        expected_fingerprint:
                            row.request_fingerprint
                    },

                    "POST"
                );

                d.hide();

                notify(result.status);

                await reload();
            }
        );
    }

    function agreementTransition(row, action) {

        dialog(

            action + " Agreement",

            [
                field(
                    "reason",
                    "Decision Reason",
                    "Small Text",
                    undefined,
                    1
                )
            ],

            "Confirm",

            async (values, d) => {

                await rpc(

                    BASE + "agreements.transition_agreement",

                    {

                        agreement: row.name,

                        action,

                        expected_fingerprint:
                            row.schedule_fingerprint,

                        reason: values.reason
                    },

                    "POST"
                );

                d.hide();

                await reload();
            }
        );
    }

    async function generateInstallments(row) {

        try {

            const preview = await rpc(

                BASE + "generation.preview_generation",

                {
                    agreement: row.name,
                    limit: 25
                },

                "POST"
            );

            previewDialog(

                "Installment Generation Preview",

                preview,

                () => rpc(

                    BASE + "generation.generate_installments",

                    {
                        agreement: row.name,
                        limit: 25
                    },

                    "POST"
                )
            );

        } catch (error) {

            errorMessage();
        }
    }


    function scheduleFields(revision=false) {

        const fields = [];

        if (!revision) {

            fields.push(

                field(
                    "agreement_title",
                    "Agreement Title",
                    "Data",
                    undefined,
                    1
                ),

                field(
                    "agreement_model",
                    "Agreement Model",
                    "Select",
                    "Fixed Outstanding\nRunning Business",
                    1
                ),

                {
                    ...field(
                        "agreement_amount",
                        "Fixed Agreement Amount",
                        "Currency"
                    ),
                    depends_on:
                        "eval:doc.agreement_model=='Fixed Outstanding'"
                }
            );
        }

        fields.push(

            field(
                "installment_amount",
                "Installment Amount",
                "Currency",
                undefined,
                1
            ),

            field(
                "start_date",
                "Start Date",
                "Date",
                undefined,
                1
            ),

            field(
                "end_date",
                "End Date",
                "Date",
                undefined,
                1
            ),

            field(
                "frequency",
                "Frequency",
                "Select",
                "Daily\nWeekly\nMonthly",
                1
            ),

            {
                ...field(
                    "interval",
                    "Repeat Every",
                    "Int",
                    undefined,
                    1
                ),
                default: 1
            }
        );

        [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ].forEach(day => {

            fields.push({

                fieldname: "day_" + day,

                label: __(day),

                fieldtype: "Check",

                default: 1

            });
        });

        fields.push({

            ...field(
                "holidays",
                "Excluded Dates",
                "Small Text"
            ),

            description:
                __("One YYYY-MM-DD date per line")
        });

        return fields;
    }


    function normalizeSchedule(values) {

        const result = {...values};

        result.working_days = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ].filter(day =>
            Boolean(Number(values["day_" + day]))
        );

        [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ].forEach(day => {
            delete result["day_" + day];
        });

        result.holidays = String(
            values.holidays || ""
        ).split(/[\n,]+/)
            .map(v => v.trim())
            .filter(Boolean);

        if (result.agreement_model === "Running Business") {

            delete result.agreement_amount;
        }

        return result;
    }


    function newAgreement() {

        const accounts = accountField();

        dialog(

            "New Recurring Agreement",

            [

                accounts.definition,

                ...scheduleFields(),

                field(
                    "purpose_code",
                    "Recovery Purpose",
                    "Select",
                    "GENERAL_RECOVERY\nSPECIFIC_INVOICE\nOPENING_BALANCE\nSPECIAL_SETTLEMENT\nOTHER",
                    1
                ),

                field(
                    "purpose_invoice",
                    "Target Invoice",
                    "Link",
                    "Sales Invoice"
                ),

                field(
                    "purpose_description",
                    "Purpose Description",
                    "Small Text"
                ),

                field(
                    "remarks",
                    "Remarks",
                    "Small Text"
                )
            ],

            "Preview Schedule",

            async (values, d) => {

                const configuration =
                    normalizeSchedule(values);

                const args = {

                    recovery_account:
                        accounts.mapping[values.account],

                    configuration: null
                };

                delete configuration.account;

                args.configuration =
                    JSON.stringify(configuration);

                const preview = await rpc(

                    BASE + "agreements.preview_agreement",

                    args,

                    "POST"
                );

                d.hide();

                previewDialog(

                    "Recurring Agreement Preview",

                    preview,

                    () => rpc(

                        BASE + "agreements.create_agreement",

                        {
                            ...args,
                            expected_fingerprint:
                                preview.schedule_fingerprint
                        },

                        "POST"
                    )
                );
            }
        );
    }


    function reviseSchedule(row) {

        dialog(

            "Revise Future Schedule",

            [

                ...scheduleFields(true),

                field(
                    "reason",
                    "Revision Reason",
                    "Small Text",
                    undefined,
                    1
                )
            ],

            "Preview Revision",

            async (values, d) => {

                const changes =
                    normalizeSchedule(values);

                delete changes.reason;

                const args = {

                    reference_doctype:
                        "Recurring Payment Agreement",

                    reference_name: row.name,

                    action: "Revise Agreement Schedule",

                    changes: JSON.stringify(changes)
                };

                const preview = await rpc(

                    BASE + "lifecycle.preview_request",

                    args,

                    "POST"
                );

                d.hide();

                previewDialog(

                    "Schedule Revision Request",

                    preview,

                    () => rpc(

                        BASE + "lifecycle.create_request",

                        {

                            ...args,

                            reason: values.reason,

                            expected_fingerprint:
                                preview.reference_fingerprint
                        },

                        "POST"
                    )
                );
            }
        );
    }


    function requestIdentity() {

        return (
            "ui-" +
            Date.now().toString(36) +
            "-" +
            Array.from(
                crypto.getRandomValues(
                    new Uint32Array(4)
                )
            ).map(n => n.toString(16)).join("")
        );
    }


    function manualAllocation(commitment=null) {

        const fields = [

            field(
                "payment_entry",
                "Payment Entry",
                "Link",
                "Payment Entry",
                1
            ),

            {

                fieldname: "allocations",

                label: __("Commitment Allocations"),

                fieldtype: "Table",

                reqd: 1,

                cannot_add_rows: false,

                in_place_edit: true,

                data: commitment
                    ? [{
                        commitment: commitment.name,
                        amount: commitment.remaining_amount
                    }]
                    : [],

                fields: [

                    {
                        ...field(
                            "commitment",
                            "Commitment",
                            "Link",
                            "Customer Payment Commitment",
                            1
                        ),
                        in_list_view: 1,
                        columns: 7
                    },

                    {
                        ...field(
                            "amount",
                            "Amount",
                            "Currency",
                            undefined,
                            1
                        ),
                        in_list_view: 1,
                        columns: 3
                    }
                ]
            },

            field(
                "reason",
                "Payment Purpose and Allocation Reason",
                "Small Text",
                undefined,
                1
            )
        ];

        dialog(

            "Allocate Customer Payment",

            fields,

            "Preview Allocation",

            async (values, d) => {

                const rows = (
                    values.allocations || []
                ).map(row => ({

                    commitment: row.commitment,

                    amount: row.amount
                }));

                const args = {

                    payment_entry:
                        values.payment_entry,

                    allocations:
                        JSON.stringify(rows),

                    reason:
                        values.reason
                };

                const request_id =
                    requestIdentity();

                const preview = await rpc(

                    BASE + "allocation.preview_allocation",

                    args,

                    "POST"
                );

                d.hide();

                previewDialog(

                    "Payment Allocation Preview",

                    preview,

                    () => rpc(

                        BASE + "allocation.allocate_payment",

                        {
                            ...args,
                            request_id
                        },

                        "POST"
                    )
                );
            }
        );
    }


    function invoiceMatching() {

        dialog(

            "Match Invoice Payment",

            [

                field(
                    "payment_entry",
                    "Payment Entry",
                    "Link",
                    "Payment Entry",
                    1
                )
            ],

            "Preview",

            async (values, d) => {

                const preview = await rpc(

                    BASE + "allocation.preview_invoice_matching",

                    values,

                    "POST"
                );

                d.hide();

                if (!(preview.allocations || []).length) {

                    showDetails(preview);

                    return;
                }

                previewDialog(

                    "Invoice Matching Preview",

                    preview,

                    () => rpc(

                        BASE + "allocation.match_invoice_payment",

                        values,

                        "POST"
                    )
                );
            }
        );
    }


    function reverseAllocation(row) {

        dialog(

            "Reverse Recovery Allocation",

            [

                field(
                    "reason",
                    "Reversal Reason",
                    "Small Text",
                    undefined,
                    1
                )
            ],

            "Reverse Allocation",

            async (values, d) => {

                const result = await rpc(

                    BASE + "allocation.reverse_allocation",

                    {

                        allocation: row.name,

                        reason: values.reason
                    },

                    "POST"
                );

                d.hide();

                showDetails(result);

                await reload();
            }
        );
    }


    function newInstruction() {

        dialog(

            "Confirm Payment Purpose",

            [

                field(
                    "payment_entry",
                    "Payment Entry",
                    "Link",
                    "Payment Entry",
                    1
                ),

                field(
                    "purpose_code",
                    "Confirmed Purpose",
                    "Select",
                    "GENERAL_RECOVERY\nSPECIFIC_INVOICE\nOPENING_BALANCE\nSPECIAL_SETTLEMENT\nOTHER",
                    1
                ),

                field(
                    "confirmed_amount",
                    "Confirmed Amount",
                    "Currency",
                    undefined,
                    1
                ),

                field(
                    "recurring_agreement",
                    "Target Recurring Agreement",
                    "Link",
                    "Recurring Payment Agreement"
                ),

                field(
                    "target_commitment",
                    "Target Commitment",
                    "Link",
                    "Customer Payment Commitment"
                ),

                field(
                    "reason",
                    "Payment Purpose Evidence",
                    "Small Text",
                    undefined,
                    1
                )
            ],

            "Confirm Purpose",

            async (values, d) => {

                const result = await rpc(

                    BASE + "instructions.confirm_payment",

                    values,

                    "POST"
                );

                d.hide();

                showDetails(result);

                await reload();
            }
        );
    }


    async function applyInstruction(row) {

        try {

            const result = await rpc(

                BASE + "instructions.apply_instruction",

                {
                    instruction: row.name
                },

                "POST"
            );

            showDetails(result);

            await reload();

        } catch (error) {

            errorMessage();
        }
    }


    function revokeInstruction(row) {

        dialog(

            "Revoke Payment Instruction",

            [

                field(
                    "reason",
                    "Revocation Reason",
                    "Small Text",
                    undefined,
                    1
                )
            ],

            "Revoke",

            async (values, d) => {

                const result = await rpc(

                    BASE + "instructions.revoke_instruction",

                    {

                        instruction: row.name,

                        reason: values.reason
                    },

                    "POST"
                );

                d.hide();

                showDetails(result);

                await reload();
            }
        );
    }


    function reconcilePayment() {

        dialog(

            "Reconcile Payment",

            [

                field(
                    "payment_entry",
                    "Payment Entry",
                    "Link",
                    "Payment Entry",
                    1
                )
            ],

            "Reconcile",

            async (values, d) => {

                const result = await rpc(

                    BASE + "allocation.reconcile_payment",

                    values,

                    "POST"
                );

                d.hide();

                showDetails(result);

                await reload();
            }
        );
    }


    async function refreshCommitment(row) {

        try {

            const result = await rpc(

                BASE + "allocation.refresh_commitment_status",

                {
                    commitment: row.name
                },

                "POST"
            );

            showDetails(result);

            await reload();

        } catch (error) {

            errorMessage();
        }
    }

    function actionMenu(parent, row) {

        const tab = state.tab;

        button(parent, "Details", async () => {

            try {

                showDetails(
                    await rpc(
                        API + "get_details",
                        {
                            register: tab,
                            name: row.name
                        }
                    )
                );

            } catch (error) {

                errorMessage();
            }
        });

        const permissions =
            state.context.permissions;

        if (tab === "Reviews" && permissions.approve
            && enabled("enable_financial_review")
            && row.review_status === "Open") {
            button(parent, "Acknowledge", () => dialog(
                "Acknowledge Financial Review",
                [field("reason","Review Notes","Small Text",undefined,1)],
                "Acknowledge",
                async (values,d) => {
                    await rpc(BASE + "review.acknowledge",
                        {review:row.name, reason:values.reason},"POST");
                    d.hide();
                    await reload();
                }
            ));
        }
        if (tab === "Reviews" && row.suggested_action
            && permissions.create && enabled("enable_agreement_lifecycle")) {
            button(parent, "Request Closure", () => lifecycleRequest(
                {name:row.reference_name}, row.suggested_action,
                "Recurring Payment Agreement"
            ));
        }

        if (
            tab === "Commitments"
            && permissions.create
            && enabled("enable_commitment_lifecycle")
            && Number(row.remaining_amount) > 0
            && ![
                "Cancelled",
                "Completed",
                "Superseded"
            ].includes(row.commitment_status)
        ) {

            button(
                parent,
                "Reschedule",
                () => lifecycleRequest(
                    row,
                    "Reschedule Commitment"
                )
            );

            if (
                row.commitment_type !==
                    "Recurring Installment"
                && enabled(
                    "enable_commitment_amount_revision"
                )
            ) {

                button(
                    parent,
                    "Revise",
                    () => lifecycleRequest(
                        row,
                        "Revise Commitment"
                    )
                );
            }

            button(
                parent,
                "Cancel",
                () => lifecycleRequest(
                    row,
                    "Cancel Commitment"
                )
            );
        }

        if (tab === "Agreements") {

            if (
                row.can_review
                && enabled("enable_recurring_commitments")
            ) {

                if (
                    row.agreement_status ===
                    "Pending Approval"
                ) {

                    ["Approve", "Reject"].forEach(
                        action => button(
                            parent,
                            action,
                            () => agreementTransition(
                                row,
                                action
                            )
                        )
                    );
                }

                if (row.agreement_status === "Approved") {

                    button(
                        parent,
                        "Activate",
                        () => agreementTransition(
                            row,
                            "Activate"
                        )
                    );
                }
            }

            if (
                permissions.create
                && row.agreement_status === "Active"
                && enabled("enable_installment_generation")
            ) {

                button(
                    parent,
                    "Generate",
                    () => generateInstallments(row)
                );
            }

            if (
                permissions.create
                && enabled("enable_agreement_lifecycle")
            ) {

                const options = {

                    Active: [
                        "Suspend Agreement",
                        "Cancel Agreement",
                        "Expire Agreement",
                        "Complete Agreement"
                    ],

                    Suspended: [
                        "Resume Agreement",
                        "Cancel Agreement",
                        "Expire Agreement",
                        "Complete Agreement"
                    ],

                    Approved: [
                        "Cancel Agreement"
                    ],

                    "Pending Approval": [
                        "Cancel Agreement"
                    ]
                };

                (options[row.agreement_status] || [])
                    .forEach(action => {

                        button(
                            parent,
                            action.replace(" Agreement", ""),
                            () => lifecycleRequest(
                                row,
                                action
                            )
                        );
                    });
            }
        }

        if (tab === "Approvals") {

            if (row.can_review) {

                ["Approve", "Reject"].forEach(
                    decision => button(
                        parent,
                        decision,
                        () => reviewLifecycle(
                            row,
                            decision
                        )
                    )
                );
            }

            if (row.can_withdraw) {

                button(
                    parent,
                    "Withdraw",
                    () => reviewLifecycle(
                        row,
                        "Withdraw"
                    )
                );
            }
        }

        if (
            tab === "Agreements"
            && permissions.create
            && enabled("enable_agreement_lifecycle")
            && enabled("enable_agreement_schedule_revision")
            && ["Active", "Suspended"]
                .includes(row.agreement_status)
        ) {

            button(
                parent,
                "Revise Schedule",
                () => reviseSchedule(row)
            );
        }

        if (
            tab === "Commitments"
            && permissions.approve
            && enabled("enable_purpose_matching")
            && [
                "Upcoming",
                "Due Today",
                "Partially Paid",
                "Broken Promise",
                "Partially Paid - Overdue"
            ].includes(row.commitment_status)
        ) {

            button(
                parent,
                "Allocate",
                () => manualAllocation(row)
            );
        }

        if (
            tab === "Commitments"
            && permissions.approve
            && enabled("enable_purpose_matching")
            && enabled("enable_commitment_status_sync")
            && !["Cancelled", "Superseded"]
                .includes(row.commitment_status)
        ) {

            button(
                parent,
                "Refresh Status",
                () => refreshCommitment(row)
            );
        }

        if (
            tab === "Allocations"
            && permissions.approve
            && enabled("enable_purpose_matching")
            && row.allocation_status === "Active"
        ) {

            button(
                parent,
                "Reverse",
                () => reverseAllocation(row)
            );
        }

        if (
            tab === "Instructions"
            && permissions.approve
            && enabled("enable_purpose_matching")
            && enabled("enable_payment_instructions")
            && row.instruction_status === "Active"
        ) {

            button(
                parent,
                "Apply",
                () => applyInstruction(row)
            );

            button(
                parent,
                "Revoke",
                () => revokeInstruction(row)
            );
        }

    }

    async function loadRows() {

        const sequence = ++state.sequence;

        const tab = state.tab;

        content.empty()
            .text(__("Loading recovery records..."));

        pagination.empty();

        const result = await rpc(

            API + "list_register",

            {

                ...scope(),

                register: tab,

                status: state.status,

                search: state.search,

                page: state.page,

                page_size: 25
            }
        );

        if (sequence !== state.sequence) return;

        content.empty();

        if (!result.rows.length) {

            $("<div>")
                .addClass("pra-empty")
                .text(__("No matching recovery records"))
                .appendTo(content);

        } else {

            const table = $("<table>")
                .addClass("table table-hover")
                .appendTo(
                    $("<div>")
                        .addClass("pra-table")
                        .appendTo(content)
                );

            const header = $("<tr>")
                .appendTo(
                    $("<thead>").appendTo(table)
                );

            columns[tab].forEach(column => {

                $("<th>")
                    .text(__(column[1]))
                    .appendTo(header);
            });

            $("<th>")
                .text(__("Actions"))
                .appendTo(header);

            const body = $("<tbody>")
                .appendTo(table);

            result.rows.forEach(row => {

                const tr = $("<tr>")
                    .appendTo(body);

                columns[tab].forEach(column => {

                    const display = column[2]
                        ? money(row[column[0]])
                        : value(row[column[0]]);

                    const cell = $("<td>").appendTo(tr);
                    if (column[0].endsWith("_status")) {
                        const status = String(display);
                        const color = ["Completed","Applied","Approved","Active","Acknowledged"].includes(status)
                            ? "green" : ["Broken Promise","Partially Paid - Overdue","Cancelled","Rejected","Expired"].includes(status)
                            ? "red" : ["Due Today","Pending Approval","Open","Suspended"].includes(status)
                            ? "orange" : "blue";
                        $("<span>").addClass("indicator-pill " + color).text(status).appendTo(cell);
                        if (row.stored_status && row.stored_status !== status) {
                            $("<div>").addClass("text-muted small")
                                .text(__("Stored:") + " " + row.stored_status).appendTo(cell);
                        }
                    } else {
                        cell.text(display);
                        if (column[0] === "review_message") {
                            cell.css({whiteSpace:"normal",minWidth:"240px",maxWidth:"440px"});
                        }
                    }
                });

                const actions = $("<td>")
                    .css({
                        display: "flex",
                        gap: "5px",
                        flexWrap: "wrap"
                    })
                    .appendTo(tr);

                actionMenu(actions, row);
            });
        }

        button(
            pagination,
            "Previous",
            () => {

                state.page--;

                loadRows().catch(errorMessage);
            }
        ).prop(
            "disabled",
            state.page <= 1
        );

        $("<span>")
            .text(__("Page") + " " + state.page)
            .appendTo(pagination);

        button(
            pagination,
            "Next",
            () => {

                state.page++;

                loadRows().catch(errorMessage);
            }
        ).prop(
            "disabled",
            !result.has_more
        );
    }

    async function reload() {

        try {

            state.context = await rpc(
                API + "get_context"
            );

            const incoming = (frappe.route_options || {}).advanced_customer;
            if (incoming) {
                delete frappe.route_options.advanced_customer;
                const matches = state.context.accounts.filter(row => row.customer === incoming);
                if (matches.length !== 1) {
                    summary.empty(); content.empty(); controls.empty(); tabs.empty(); pagination.empty();
                    info.text(__("No unique permitted recovery account for this customer."));
                    return;
                }
                state.account = matches[0].name;
                state.page = 1;
                state.tab = "Commitments";
                state.status = "";
                state.search = "";
            }

            if (
                state.account
                && !state.context.accounts.some(
                    row => row.name === state.account
                )
            ) {
                state.account = "";
            }

            info.empty();

            $("<strong>")
                .text(state.context.company)
                .appendTo(info);

            const active = enabled(
                "enable_advanced_commitments"
            );

            $("<div>")
                .addClass(
                    active
                        ? "text-muted small"
                        : "alert alert-info"
                )
                .text(
                    active
                        ? __("Advanced recovery features available according to settings and permissions.")
                        : __("Monitoring mode: advanced recovery actions are disabled.")
                )
                .appendTo(info);

            renderTabs();

            renderControls();

            await Promise.all([
                loadSummary(),
                loadRows()
            ]);

        } catch (error) {

            errorMessage();
        }
    }

    page.set_secondary_action(
        __("Reload"),
        reload
    );

    page.add_menu_item(
        __("Payment Recovery Center"),
        () => frappe.set_route(
            "payment-recovery-center"
        )
    );

    wrapper.pr_advanced_reload = reload;
};

frappe.pages["advanced-recovery-center"].on_page_show =
function(wrapper) {

    if (wrapper.pr_advanced_reload) {

        wrapper.pr_advanced_reload();
    }
};
