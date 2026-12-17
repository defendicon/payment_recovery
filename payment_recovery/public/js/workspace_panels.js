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


window.payment_recovery_ui.mountAdvanced = function(options) {

    const embedded = Boolean(options.customer);
    const page = options.page;
    const alive = () => (!options.isCurrent || options.isCurrent())
        && (!embedded || document.documentElement.contains(page.main[0]));
    const makeDialog = definition => window.payment_recovery_ui.panelDialog(options, alive, definition);
    const panelCall = request => window.payment_recovery_ui.panelRequest(options, alive, request);
    const route = (...args) => {
        if (!alive()) return;
        if (options.company) frappe.route_options = {...frappe.route_options, company: options.company};
        return frappe.set_route(...args);
    };


    const BASE = "payment_recovery.commitments.";
    const API = BASE + "center.";

    const root = $("<div>")
        .addClass("pr-advanced pr-ui-surface")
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
        tab: options.register || "Commitments",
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

            panelCall({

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
        if (!alive()) return;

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

        if (embedded) {
            const scoped = state.context.accounts.find(row => row.name === state.account);
            if (!scoped) return;
            function restrict(def) {
                if (def.fieldtype === "Table") (def.fields || []).forEach(restrict);
                const filters = {company: state.context.company};
                if (def.options === "Payment Entry") Object.assign(filters, {party_type:"Customer",party:scoped.customer,payment_type:"Receive"});
                else if (def.options === "Sales Invoice") Object.assign(filters,{customer:scoped.customer,docstatus:1});
                else if (["Customer Payment Commitment","Recurring Payment Agreement"].includes(def.options)) Object.assign(filters,{customer:scoped.customer,recovery_account:scoped.name});
                else return;
                def.get_query = () => ({filters});
            }
            fields.forEach(restrict);
        }
        const d = makeDialog({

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

        const d = makeDialog({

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

        const d = makeDialog({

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

        if (!alive()) return;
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
        if (embedded) return;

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

    let accountPicker = null;
    let registerSearch = null;
    function renderControls() {

        if (accountPicker) accountPicker.destroy();
        if (registerSearch) registerSearch.cancel();
        controls.empty();

        if (!embedded) {
        accountPicker = window.payment_recovery_ui.customerSelector({
            parent: controls,
            search(args, success) {
                const term = String(args.search || "").trim().toLowerCase();
                const accounts = state.context.accounts.filter(row =>
                    [row.customer_name, row.customer].some(value =>
                        String(value || "").toLowerCase().includes(term)));
                const offset = (args.page - 1) * args.page_size;
                success({records: accounts.slice(offset, offset + args.page_size).map(row => ({
                    name: row.name, customer_name: row.customer_name || row.customer,
                    customer_id: row.customer
                })), has_next: offset + args.page_size < accounts.length});
            },
            onSelect(account) { state.account = account; state.page = 1; reload(); },
            onClear() { state.account = ""; state.page = 1; reload(); }
        });
        accountPicker.input.attr("placeholder", __("All permitted customers"));
        const chosen = state.context.accounts.find(row => row.name === state.account);
        if (chosen) accountPicker.setValue(chosen.name, chosen.customer_name || chosen.customer);

        }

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

            if (registerSearch) registerSearch.cancel();
            state.search = String(search.val() || "").trim();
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

        window.payment_recovery_ui.recordSearch(search);
        registerSearch = window.payment_recovery_ui.liveSearch(search, () => {
            state.search = String(search.val() || "").trim();
            state.page = 1;
            loadRows().catch(errorMessage);
        }, {invalidate: () => { state.sequence++; }});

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
                row.recovery_status === "Active" && (!embedded || row.name === state.account)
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

        if (!alive() || sequence !== state.sequence) return;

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

        if (registerSearch) registerSearch.cancel();
        state.sequence++;
        try {

            state.context = await rpc(
                API + "get_context"
            );

            if (!alive()) return;
            const incoming = embedded ? options.customer : (frappe.route_options || {}).advanced_customer;
            if (incoming) {
                if (!embedded) delete frappe.route_options.advanced_customer;
                const matches = state.context.accounts.filter(row => row.customer === incoming);
                if (matches.length !== 1) {
                    summary.empty(); content.empty(); controls.empty(); tabs.empty(); pagination.empty();
                    info.text(__("No unique permitted recovery account for this customer."));
                    return;
                }
                state.account = matches[0].name;
                state.page = 1;
                if (!embedded) state.tab = "Commitments";
                state.status = "";
                state.search = "";
            }

            if (
                state.account
                && !state.context.accounts.some(
                    row => row.name === state.account
                )
            ) {
                if (embedded) { info.text(__("Customer recovery account unavailable.")); return; }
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

    if (!embedded) {
    page.set_secondary_action(
        __("Reload"),
        reload
    );

    page.add_menu_item(
        __("Payment Recovery Center"),
        () => route(
            "payment-recovery-center"
        )
    );

    }
    return {reload: reload};
};

window.payment_recovery_ui.mountCredit = function(options) {

    const embedded = Boolean(options.customer);
    const page = options.page;
    const alive = () => (!options.isCurrent || options.isCurrent())
        && (!embedded || document.documentElement.contains(page.main[0]));
    const makeDialog = definition => window.payment_recovery_ui.panelDialog(options, alive, definition);
    const panelCall = request => window.payment_recovery_ui.panelRequest(options, alive, request);
    const route = (...args) => {
        if (!alive()) return;
        if (options.company) frappe.route_options = {...frappe.route_options, company: options.company};
        return frappe.set_route(...args);
    };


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
        .addClass("pr-credit-center pr-ui-surface")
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

        panelCall({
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

        window.payment_recovery_ui.recordSearch(search);
        window.payment_recovery_ui.liveSearch(search, function() {
            draw();
            updateCustomerRiskCells();
        }, {delay: 120});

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

        const rows = data.pending_approvals.filter(row => !embedded || row.customer === options.customer);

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

        return panelCall({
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
        const healthAware = data.amount_scope === "Verified recent detected conditions only";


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
                + (healthAware ? __("Latest verified risk detection") : __("Latest open-risk detection"))
                + ": "
                + (
                    hasSnapshot
                        ? riskDateTime(data.latest_detection)
                        : (healthAware ? __("No verified current risk snapshot") : __("No open-risk snapshot"))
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
            healthAware ? "Verified current aging conditions" : "Open aging conditions",
            String(data.open_conditions || 0),
            String(data.customers_at_risk || 0)
                + " " + __("unique customers"),
            "#4387c9"
        );

        const unverifiedCount = Number(data.unverified_conditions || 0);
        if (unverifiedCount > 0) {
            $("<div>")
                .addClass("alert alert-warning")
                .css({marginTop: "12px", marginBottom: "8px"})
                .text(__("Stored aging conditions awaiting verified assessment")
                    + ": " + unverifiedCount + ". "
                    + __("These conditions remain in history and are excluded from current amounts and aging alerts."))
                .appendTo(section);
        }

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
                    + __("Sales enforcement follows company policy")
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

                const dialog = makeDialog({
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

        window.payment_recovery_ui.recordSearch(search);
        const riskSearch = window.payment_recovery_ui.liveSearch(search, applyFilters, {
            invalidate: () => { riskRequestSequence++; }
        });

        [severity, status, size].forEach(field => field.on("change", () => {
            riskSearch.cancel(); applyFilters();
        }));

        loadRecords();
    }


    function showCustomerRiskHistory(customer) {

        const dialog = makeDialog({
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
        if (!alive()) return;
        if (embedded && (profile.customer !== options.customer || currentTab === "Approvals")) return;

        const dialog = embedded ? {hide(){},show(){},fields_dict:{profile:{$wrapper:content.empty()}}} : makeDialog({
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

                        route(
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

        if (!embedded) button(
            actions,
            "Customer 360",
            function() {

                dialog.hide();

                frappe.route_options = {
                    customer: profile.customer
                };

                route("customer-360");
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

        const dialog = makeDialog({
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
            makeDialog(options);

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

                if (!alive()) return;
                data = result;

                if (embedded) {
                    summary.hide(); secondaryMetrics.hide(); riskOverview.hide(); controls.empty(); tabs.empty();
                    button(tabs,"Credit Profile", () => {currentTab="Customers"; loadData();},currentTab!=="Approvals");
                    button(tabs,"Pending Approvals", () => {currentTab="Approvals"; loadData();},currentTab==="Approvals");
                    if (currentTab === "Approvals") renderApprovals();
                    else { content.text(__("Loading credit profile...")); openProfile(options.customer); }
                    return;
                }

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

    if (!embedded) {
    page.set_primary_action(
        __("Refresh"),
        loadData,
        "refresh"
    );

    page.add_inner_button(
        __("Permanent Requests"),
        () => route(
            "List", "Credit Limit Request"
        ),
        __("Credit History")
    );

    page.add_inner_button(
        __("Temporary Requests"),
        () => route(
            "List", "Temporary Credit Request"
        ),
        __("Credit History")
    );

    page.add_inner_button(
        __("Hold & Release History"),
        () => route(
            "List", "Credit Hold Request"
        ),
        __("Credit History")
    );

    page.add_inner_button(
        __("Recovery Center"),
        () => route(
            "payment-recovery-center"
        )
    );

    }
    return {reload: loadData};
};

window.payment_recovery_ui.mountRecovery = function(options) {

    const embedded = Boolean(options.customer);
    const page = options.page;
    const alive = () => (!options.isCurrent || options.isCurrent())
        && (!embedded || document.documentElement.contains(page.main[0]));
    const makeDialog = definition => window.payment_recovery_ui.panelDialog(options, alive, definition);
    const panelCall = request => window.payment_recovery_ui.panelRequest(options, alive, request);
    const route = (...args) => {
        if (!alive()) return;
        if (options.company) frappe.route_options = {...frappe.route_options, company: options.company};
        return frappe.set_route(...args);
    };


    const root = $("<div>")
        .addClass("pr-dashboard pr-ui-surface")
        .appendTo(page.main);

    $('<button>').attr('type','button').addClass('btn btn-default btn-sm')
        .text(__('Communications')).on('click',() => {
            frappe.route_options={communication_customer:options.customer || null};
            route('recovery-communication-center');
        }).appendTo(root);

    if (!document.getElementById("pr-recovery-dashboard-css")) $("<style>",{id:"pr-recovery-dashboard-css"}).text(`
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
    `).appendTo(document.head);

    const modes = $("<div>").addClass("pr-links").prependTo(root).toggle(!embedded);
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

    let simple = !embedded;
    const quick = embedded ? null : window.payment_recovery_ui.simpleRecovery({
        root, panelCall, openWhatsApp, money, date, reload: loadDashboard
    });
    const basic = button(modes, __("Simple Recovery"), () => setMode(true));
    const full = button(modes, __("Full Dashboard"), () => setMode(false));

    function setMode(enabled) {
        simple = enabled;
        basic.attr("aria-pressed", enabled).toggleClass("btn-primary", enabled).toggleClass("btn-default", !enabled);
        full.attr("aria-pressed", !enabled).toggleClass("btn-primary", !enabled).toggleClass("btn-default", enabled);
        root.children("button").add(cards).add(links).add(tableWrap).toggle(!enabled);
        quick.host.toggle(enabled);
        renderTable();
    }

    function shortcut(label, doctype) {
        button(links, label, () => {
            route("List", doctype);
        });
    }

    shortcut("Recovery Accounts", "Customer Recovery Account");
    shortcut("Payment Commitments", "Customer Payment Commitment");
    shortcut("Follow-up History", "Payment Recovery Follow-up");

    const settingsButton = button(
        links,
        "Recovery Settings",
        () => {
            if (!options.company || options.isDefaultCompany) route('Form', 'Payment Recovery Settings');
            else route('Form', 'Recovery Company Settings', options.company);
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

        if (simple) {
            quick.render(rows, data);
            return;
        }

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
                route(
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

        const dialog = makeDialog({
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

                panelCall({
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

        panelCall({
            method: "payment_recovery.dashboard.get_dashboard",
            freeze: true,
            freeze_message: __("Loading Recovery Center..."),
            callback: function(response) {

                if (!alive()) return;
                data = response.message;

                if (!data) return;
                if (embedded) {
                    data = {...data,customers:(data.customers || []).filter(row => row.customer === options.customer)};
                    links.hide(); cards.hide(); toolbar.hide();
                    meta.text(__("Customer recovery actions"));
                    renderTable();
                    return;
                }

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
                renderCards();
                setMode(simple);
            }
        });
    }

    window.payment_recovery_ui.recordSearch(search);
    window.payment_recovery_ui.liveSearch(search, renderTable, {delay: 120});
    statusFilter.on("change", renderTable);
    priorityFilter.on("change", renderTable);

    if (!embedded) {
    page.set_secondary_action(
        __("Reload Dashboard"),
        loadDashboard
    );


    // PHASE 4F ADVANCED RECOVERY NAVIGATION

    page.add_menu_item(
        __("Advanced Recovery Center"),
        () => route(
            "advanced-recovery-center"
        )
    );

    $("<button>")
        .attr("type", "button")
        .addClass("btn btn-primary btn-sm")
        .text(__("Advanced Recovery"))
        .on("click", function() {
            route(
                "advanced-recovery-center"
            );
        })
        .insertBefore(cards)
        .css("margin-bottom", "12px");

    }
    if (!embedded) setMode(true);
    // PHASE 5 CUSTOMER FORECAST INTEGRATION

    if (
        embedded &&
        typeof window.payment_recovery_ui.mountForecast === "function"
    ) {
        window.payment_recovery_ui.mountForecast(options);
    }

    return {reload: loadDashboard};
};

// Phase 5 - Customer Forecast Panel

window.payment_recovery_ui.mountForecast = function(options) {

    const parent = options.page.main;
    const customer = options.customer;
    const alive = () => (!options.isCurrent || options.isCurrent())
        && document.documentElement.contains(parent[0]);
    const panelCall = request => window.payment_recovery_ui.panelRequest(options, alive, request);
    const route = (...args) => {
        if (!alive()) return;
        if (options.company) frappe.route_options = {...frappe.route_options, company: options.company};
        return frappe.set_route(...args);
    };

    if (!customer) return;

    const root = $("<div>")
        .addClass("pr-forecast-center pr-customer-forecast")
        .appendTo(parent);

    $("<h5>")
        .text(__("Customer Recovery Forecast"))
        .appendTo(root);

    const toolbar = $("<div>")
        .addClass("pr-fc-toolbar")
        .appendTo(root);

    const horizon = $("<select>")
        .addClass("form-control pr-fc-horizon")
        .appendTo(toolbar);

    [7, 15, 30, 60, 90].forEach(days => {
        $("<option>")
            .val(days)
            .text(days + " Days")
            .appendTo(horizon);
    });

    horizon.val("30");

    const refresh = $("<button>")
        .attr("type", "button")
        .addClass("btn btn-default btn-sm")
        .text(__("Refresh"))
        .appendTo(toolbar);

    const status = $("<div>")
        .addClass("pr-fc-status")
        .appendTo(root);

    const content = $("<div>").appendTo(root);

    let sequence = 0;

    function metric(container, label, amount, currency) {

        const card = $("<div>")
            .addClass("pr-fc-metric")
            .appendTo(container);

        $("<div>")
            .addClass("pr-fc-label")
            .text(label)
            .appendTo(card);

        $("<div>")
            .addClass("pr-fc-value")
            .text(format_currency(
                Number(amount || 0),
                currency
            ))
            .appendTo(card);
    }

    async function loadForecast() {

        if (!alive()) return;
        const request = ++sequence;

        content.empty();
        status.text(__("Loading forecast..."));

        refresh.prop("disabled", true);

        try {

            const response = await panelCall({
                method:
                    "payment_recovery.forecasting.api."
                    + "get_customer_forecast_panel",
                args: {
                    customer: customer,
                    days: Number(horizon.val())
                }
            });

            if (
                request !== sequence ||
                !alive() || !document.documentElement.contains(root[0])
            ) return;

            const data = response.message;

            if (!data || data.status === "DISABLED") {
                status.text(__("Forecasting is disabled."));
                return;
            }

            status.text(
                (data.status === "PREVIEW"
                    ? __("Management preview")
                    : __("Forecast enabled"))
                + " | "
                + data.from_date
                + " — "
                + data.to_date
            );

            const cards = $("<div>")
                .addClass("pr-fc-metrics")
                .appendTo(content);

            const s = data.summary || {};

            [
                ["Combined Projection", s.combined_projection],
                ["Committed", s.committed],
                ["Scheduled", s.scheduled],
                ["Behavioral Estimate", s.behavioral_estimate],
                ["Overdue Backlog", s.overdue_backlog],
                ["Actual Receipts", s.actual_receipts]
            ].forEach(([label, value]) => {
                metric(cards, __(label), value, data.currency);
            });

            $("<p>")
                .addClass("text-muted")
                .text(__(
                    "Gross projection including estimates. "
                    + "Not guaranteed cash receipts."
                ))
                .appendTo(content);

            // Phase 5 financial reconciliation panel

            const reconciliation = data.reconciliation || {};

            const review = (reconciliation.customers || [])
                .find(row => row.customer === customer);

            if (review && review.review_required) {

                const panel = $("<div>")
                    .addClass("pr-fc-panel")
                    .appendTo(content);

                $("<h5>")
                    .text(__("Financial Reconciliation"))
                    .appendTo(panel);

                $("<p>")
                    .addClass("text-warning")
                    .text(__(
                        "Outstanding promises exceed live receivables."
                    ))
                    .appendTo(panel);

                const grid = $("<div>")
                    .addClass("pr-fc-metrics")
                    .appendTo(panel);

                [
                    ["Live Outstanding", review.outstanding],
                    ["Total Promises", review.total_promises],
                    ["Excess Promises", review.excess_promises],
                    ["Recoverable Overdue Cap", review.recoverable_overdue_cap],
                    ["Balance-Capped Projection", review.balance_capped_projection]
                ].forEach(([label, value]) => {
                    metric(grid, __(label), value, data.currency);
                });

                $("<p>")
                    .addClass("text-muted")
                    .text(__(
                        "Historical promises remain unchanged. "
                        + "Review commitments before recovery."
                    ))
                    .appendTo(panel);
            }

            const achievement = data.target_achievement || {};

            if (achievement.status === "READY") {

                const panel = $("<div>")
                    .addClass("pr-fc-panel")
                    .appendTo(content);

                $("<h5>")
                    .text(__("Customer Recovery Targets"))
                    .appendTo(panel);

                const targets = achievement.targets || [];

                if (!targets.length) {
                    $("<p>")
                        .addClass("text-muted")
                        .text(__("No active customer recovery target."))
                        .appendTo(panel);
                }

                targets.forEach(target => {

                    $("<p>")
                        .text(target.from_date + " — " + target.to_date)
                        .appendTo(panel);

                    const grid = $("<div>")
                        .addClass("pr-fc-metrics")
                        .appendTo(panel);

                    [
                        ["Total Target", target.target_amount],
                        ["Target to Date", target.target_to_date],
                        ["Actual Receipts", target.actual_receipts],
                        ["Remaining Target", target.remaining_target],
                        ["Shortfall", target.shortfall_to_date]
                    ].forEach(([label, value]) => {
                        metric(grid, __(label), value, data.currency);
                    });

                    $("<p>")
                        .text(
                            __("Achievement") + ": "
                            + (target.achievement_percent == null
                                ? "—"
                                : target.achievement_percent + "%")
                        )
                        .appendTo(panel);
                });
            }

            const plans = data.recovery_plan || [];

            if (plans.length) {

                const panel = $("<div>")
                    .addClass("pr-fc-panel")
                    .appendTo(content);

                $("<h5>")
                    .text(__("Recommended Recovery Actions"))
                    .appendTo(panel);

                plans.forEach(row => {

                    $("<p>")
                        .text(
                            row.recommended_action || "—"
                        )
                        .appendTo(panel);

                });
            }

        } catch (error) {

            if (request === sequence) {
                status.text(
                    __("Unable to load customer forecast.")
                );
            }

        } finally {

            if (request === sequence) {
                refresh.prop("disabled", false);
            }
        }
    }

    horizon.on("change", loadForecast);
    refresh.on("click", loadForecast);

    loadForecast();

    return {reload: loadForecast};
};
