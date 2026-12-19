window.payment_recovery_ui = window.payment_recovery_ui || {};

window.payment_recovery_ui.simpleRecovery = function({
    root, panelCall, openWhatsApp, money, date, reload
}) {
    function add(parent, tag, text, css) {
        return $("<" + tag + ">").addClass(css || "").text(text ?? "").appendTo(parent);
    }
    function button(parent, label, click) {
        return add(parent, "button", __(label), "btn btn-sm btn-default")
            .attr("type", "button").on("click", click);
    }

    const host = add(root, "div", "", "pr-simple");
    const queue = add(host, "div", "", "prs-queue");
    const detail = add(host, "section", "", "prs-detail");
    // Drafts are local to this company mount, never written to browser storage.
    const drafts = new Map();
    let selected, current, rows, data, saving = false, revision = 0;
    let update = () => {};

    function render(items, dashboard) {
        rows = items;
        data = dashboard;
        queue.empty();
        if (!rows.length) {
            ++revision;
            current = null;
            detail.text(__("No matching recovery customers."));
            return;
        }
        const row = rows.find(item => item.name === selected) || rows[0];
        selected = row.name;
        for (const item of rows) {
            const entry = add(queue, "button", "", "prs-account")
                .attr({type: "button", "aria-pressed": item === row})
                .on("click", () => {
                    selected = item.name;
                    render(rows, data);
                });
            add(entry, "strong", item.customer_name || item.customer);
            add(entry, "span", money(item.outstanding_balance));
            add(entry, "small", __(item.followup_status) + " · " + date(item.next_followup_date),
                item.followup_status === "Missed" ? "pr-missed" : "");
        }
        const active = queue.find('[aria-pressed="true"]')[0];
        if (active.offsetTop < queue[0].scrollTop ||
            active.offsetTop + active.offsetHeight > queue[0].scrollTop + queue[0].clientHeight) {
            queue[0].scrollTop = active.offsetTop;
        }
        if (current === row) return update();
        current = row;
        show(row, ++revision);
    }

    function show(row, version) {
        detail.empty();
        update = () => {};
        const header = add(detail, "div", "", "prs-row");
        const who = add(header, "div");
        add(who, "h4", row.customer_name || row.customer);
        add(who, "small", [row.customer, __(row.priority), __("Next") + " " +
            date(row.next_followup_date)].join(" · "));
        const balance = add(header, "div");
        add(balance, "small", __("Outstanding"));
        const outstanding = add(balance, "strong", money(row.outstanding_balance), "prs-total");
        const projection = add(detail, "div", "", "prs-projection");
        if (row.last_payment_date) {
            add(detail, "small", __("Last payment") + " · " + money(row.last_payment_amount)
                + " · " + date(row.last_payment_date));
        }
        const contact = add(detail, "div", "", "pr-links");
        const promises = add(detail, "div");
        const blockPromise = data.can_create_followup ? editor(row, version, contact) : null;
        if (!data.can_create_followup && data.can_whatsapp) button(contact, "WhatsApp", () => openWhatsApp(row));

        const tabs = add(detail, "div", "", "pr-links");
        const records = add(detail, "div");
        let sequence = 0;
        let paymentView = "consolidated";
        function view(kind, page = 1, period = null) {
            const request = ++sequence;
            records.empty();
            if (!kind) return;
            const ledger = kind === "ledger";
            const args = {customer: row.customer};
            let from, to;
            if (ledger) {
                const controls = add(records, "div", "", "pr-toolbar");
                const field = (label, value) => add(add(controls, "label", __(label)), "input", "", "form-control")
                    .attr({type:"date", max:data.date}).val(value);
                from = field("From date", period?.from_date || "");
                to = field("To date", period?.to_date || data.date);
                const mode = add(add(controls, "label", __("Payments")), "select", "", "form-control");
                add(mode, "option", __("Consolidated")).val("consolidated");
                add(mode, "option", __("Invoice-wise")).val("detailed");
                function applyPeriod() {
                    if (!to.val() || from.val() > to.val() || to.val() > data.date) {
                        mode.val(paymentView);
                        return frappe.msgprint(__("Choose a valid period ending today or earlier."));
                    }
                    paymentView = mode.val();
                    view(kind, 1, {from_date:from.val(), to_date:to.val()});
                }
                mode.val(paymentView).on("change", applyPeriod);
                args.payment_view = paymentView;
                button(controls, "Apply", applyPeriod);
                button(controls, "All dates", () => view(kind));
                button(controls, "Close", () => view(null));
                if (period?.from_date) args.from_date = period.from_date;
                args.to_date = to.val();
            } else Object.assign(args, {kind, page});
            const result = add(records, "div", __("Loading…"));
            let nextPage;
            if (!ledger) {
                const nav = add(records, "div", "", "pr-links prs-pages");
                nextPage = button(nav, "Next", () => view(kind, page + 1)).prop("disabled", true);
                button(nav, "Previous", () => view(kind, page - 1)).prop("disabled", page === 1);
                button(nav, "Close", () => view(null));
                add(nav, "small", __("Page") + " " + page);
            }
            panelCall({
                method: ledger ? "payment_recovery.customer360.ledger_api.get_full_statement"
                    : "payment_recovery.summary.transactions",
                type: "GET", args,
                callback({message}) {
                    if (revision !== version || request !== sequence) return;
                    result.empty();
                    if (!message?.records) return result.text(__("Statement unavailable. Reload to try again."));
                    if (ledger) {
                        if (message.customer !== row.customer || message.company !== data.company) {
                            return result.text(__("Account changed. Reload the ledger."));
                        }
                        from.val(message.from_date);
                        to.val(message.to_date);
                        renderLedger(result, message, () => revision === version && request === sequence
                            && document.documentElement.contains(result[0]));
                        from.add(to).on("change", () => {
                            ++sequence;
                            result.text(__("Select Apply to load the new dates."));
                        });
                        return;
                    }
                    const table = add(add(result, "div", "", "pr-ledger"), "table", "", "table");
                    const head = add(add(table, "thead"), "tr");
                    for (const title of ["Date","Voucher","Amount"]) add(head, "th", __(title));
                    const body = add(table, "tbody");
                    for (const entry of message.records) {
                        const tr = add(body, "tr");
                        add(tr, "td", date(entry.posting_date));
                        add(tr, "td", entry.voucher_no);
                        add(tr, "td", money(entry.amount));
                    }
                    if (!message.records.length) add(result, "p", __("No visible entries."));
                    nextPage.prop("disabled", !message.has_next);
                },
                error() {
                    if (revision === version && request === sequence) result.text(__("Could not load transactions."));
                }
            });
        }

        const history = add(detail, "div", "", "prs-history");
        function load() {
            history.text(__("Loading recent conversations…"));
            panelCall({
                method: "payment_recovery.dashboard.get_account_summary",
                type: "GET",
                args: {recovery_account: row.name},
                callback({message}) {
                    if (version !== revision || !message) return;
                    const orders = message.orders;
                    if (orders) {
                        outstanding.text(money(orders.current));
                        detail.find('input[type="number"]').attr("max", orders.current);
                        const breakdown = add(projection, "details");
                        const line = add(breakdown, "summary");
                        add(line, "span", __("Pending Sales Orders") + " (" + orders.items.length + ")");
                        add(line, "strong", money(orders.pending));
                        const estimate = add(line, "span", __("Expected balance"));
                        add(estimate, "strong", money(orders.expected));
                        for (const item of orders.items) {
                            const entry = add(breakdown, "div", "", "prs-row");
                            add(entry, "a", item.name).attr({
                                href: "/desk/sales-order/" + encodeURIComponent(item.name),
                                target: "_blank", rel: "noopener noreferrer"
                            });
                            add(entry, "span", date(item.date));
                            add(entry, "span", Number(item.billed) + "% " + __("billed"));
                            add(entry, "strong", money(item.remaining));
                        }
                        add(breakdown, "small", __("Expected balance = current outstanding + unbilled orders. This estimate is not posted to the ledger."));
                    } else {
                        add(projection, "small", __("Pending Sales Orders and expected balance unavailable."));
                    }
                    for (const [kind, label] of [["invoices","Invoices"],["payments","Payments"],["ledger","Ledger"]]) {
                        if (message[kind]) button(tabs, label, () => view(kind));
                    }
                    for (const number of message.numbers) {
                        if (/^923\d{9}$/.test(number)) {
                            add(contact, "a", __("Call") + " +" + number, "btn btn-sm btn-default")
                                .attr("href", "tel:+" + number)
                                .on("click", () => detail.find("select").val("Phone Call").trigger("change"));
                        }
                    }
                    if (message.promises?.length) blockPromise?.();
                    for (const p of message.promises || []) {
                        add(promises, "div", __("Promise") + " · " + money(p.remaining_amount)
                            + " " + __("remaining") + " · " + date(p.promised_date)
                            + " · " + __(p.commitment_status), "prs-promise");
                    }
                    history.empty();
                    if (!message.history) return;
                    add(history, "strong", __("Recent conversations"));
                    if (!message.history.length) add(history, "div", __("No follow-ups yet."));
                    for (const entry of message.history) {
                        const line = add(history, "div");
                        add(line, "small", [frappe.datetime.str_to_user(entry.followup_datetime),
                            __(entry.contact_method), __(entry.outcome)].join(" · "));
                        add(line, "div", entry.remarks);
                    }
                },
                error() {
                    if (version !== revision) return;
                    history.text(__("Could not load account details. "));
                    button(history, "Retry", load);
                }
            });
        }
        load();
    }

    function renderLedger(parent, statement, current) {
        const {summary, records, currency, company, customer, from_date, to_date} = statement;
        add(parent, "strong", __("Customer ledger") + " · " + currency + " · " +
            date(from_date) + " – " + date(to_date) + " · " + records.length + " " + __("entries"));
        const totals = add(parent, "div", "", "pr-summary");
        for (const [label, amount] of [["Opening", summary.opening_balance], ["Debit", summary.total_debit],
            ["Credit", summary.total_credit], ["Closing", summary.closing_balance]]) {
            add(add(totals, "div", __(label)), "strong", money(amount));
        }
        const actions = add(parent, "div", "", "pr-links");
        const preview = add(parent, "div");
        const notice = add(parent, "div").attr("role", "status");
        let previewUrl, observer;
        function closePreview() {
            observer?.disconnect();
            preview.empty();
            if (previewUrl) URL.revokeObjectURL(previewUrl);
            previewUrl = null;
        }
        async function download(format) {
            if (!current()) return;
            const pdf = format !== "xlsx";
            const query = new URLSearchParams({company, customer, from_date, to_date,
                payment_view: statement.payment_view,
                expected_fingerprint: statement.statement_fingerprint, export_format: format});
            actions.find("button").prop("disabled", true);
            notice.text(__("Preparing statement…"));
            try {
                const response = await fetch("/api/method/payment_recovery.customer360.ledger_export.export_statement?" + query,
                    {credentials:"same-origin", cache:"no-store"});
                if (!response.ok) throw Error();
                const blob = await response.blob();
                const signature = await blob.slice(0, pdf ? 5 : 2).text();
                if (signature !== (pdf ? "%PDF-" : "PK")) throw Error();
                if (!current()) return;
                const url = URL.createObjectURL(blob);
                notice.empty();
                if (format === "print") {
                    closePreview();
                    previewUrl = url;
                    observer = new MutationObserver(() => {
                        if (!preview[0].isConnected) closePreview();
                    });
                    observer.observe(document.body, {childList:true, subtree:true});
                    button(preview, "Close preview", closePreview);
                    add(preview, "iframe").attr({src:url, title:__("Statement PDF")});
                    return;
                }
                const link = document.createElement("a");
                link.href = url;
                link.download = ["Ledger", customer.replace(/[^a-z0-9_-]/gi, "_"), from_date, to_date].join("_") + "." + format;
                link.click();
                setTimeout(() => URL.revokeObjectURL(url), 60000);
            } catch {
                if (current()) notice.text(__("Export failed. Apply the dates again to refresh the statement and retry."));
            } finally {
                if (current()) actions.find("button").prop("disabled", false);
            }
        }
        button(actions, "Preview PDF", () => download("print"));
        button(actions, "Download PDF", () => download("pdf"));
        button(actions, "Download Excel", () => download("xlsx"));
        const wrap = add(parent, "div", "", "pr-ledger pr-statement").attr("tabindex", 0);
        const table = add(wrap, "table", "", "table");
        const head = add(add(table, "thead"), "tr");
        for (const label of ["Date", "Voucher type", "Voucher", "Account", "Entry", "Debit", "Credit", "Balance"]) {
            add(head, "th", __(label));
        }
        const body = add(table, "tbody");
        const footer = add(add(table, "tfoot"), "tr");
        add(footer, "th", __("Period totals / Closing balance")).attr({scope:"row", colspan:5});
        for (const amount of [summary.total_debit, summary.total_credit, summary.closing_balance]) {
            add(footer, "td", money(amount));
        }
        let index = 0;
        function batch() {
            if (!current()) return;
            const stop = Math.min(index + 200, records.length);
            const fragment = document.createDocumentFragment();
            for (; index < stop; index++) {
                const r = records[index];
                const tr = document.createElement("tr");
                const posting = tr.insertCell();
                posting.textContent = date(r.posting_date);
                for (const value of [r.voucher_type, r.voucher_no, r.account,
                    r.is_opening === "Yes" ? __("Opening") : __("Regular")]) {
                    tr.insertCell().textContent = value;
                }
                for (const [side, label] of [["debit", "Dr"], ["credit", "Cr"]]) {
                    const cell = tr.insertCell();
                    if (Number(r[side]) === 0) {
                        cell.textContent = "—";
                        continue;
                    }
                    const badge = document.createElement("span");
                    badge.className = "prs-side prs-" + side;
                    badge.textContent = label;
                    badge.title = side === "debit" ? __("Debit") : __("Credit");
                    posting.appendChild(badge);
                    cell.className = "prs-" + side;
                    cell.textContent = money(r[side]);
                }
                tr.insertCell().textContent = money(r.balance);
                fragment.appendChild(tr);
            }
            body[0].appendChild(fragment);
            if (index < records.length) requestAnimationFrame(batch);
        }
        batch();
        if (!records.length) add(parent, "p", __("No entries in this period."));
    }

    function editor(row, version, contact) {
        const defaults = {
            method: "Phone Call", next: frappe.datetime.add_days(data.date, 1),
            notes: "", amount: "", outcome: ""
        };
        const draft = drafts.get(row.name) || {...defaults};
        function bind(control, key) {
            return control.val(draft[key]).on("input change", () => {
                draft[key] = control.val();
                drafts.set(row.name, draft);
                cancel.prop("disabled", saving);
            });
        }
        const method = add(contact, "select", "", "form-control").attr("aria-label", __("Contact method"));
        for (const value of ["Phone Call", "WhatsApp", "Visit", "SMS", "Other"]) {
            add(method, "option", __(value)).val(value);
        }
        bind(method, "method");
        if (data.can_whatsapp) button(contact, "WhatsApp", () => {
            method.val("WhatsApp").trigger("change");
            openWhatsApp(row);
        });

        add(detail, "strong", __("What happened?"));
        const choices = add(detail, "div", "", "prs-choices");
        const fields = add(detail, "div", "", "prs-row");
        function input(type, key) {
            const wrap = add(fields, "div", "", "prs-field");
            const label = add(wrap, "label");
            const caption = add(label, "span");
            const control = bind(add(label, "input", "", "form-control").attr("type", type), key);
            return {wrap, caption, control};
        }
        const amount = input("number", "amount");
        amount.caption.text(__("Promised amount"));
        amount.control.attr({min: "0.01", step: "0.01", max: row.outstanding_balance});
        button(amount.wrap, "Full balance", () =>
            amount.control.val(amount.control.attr("max")).trigger("input"));
        const next = input("date", "next");
        next.control.attr("min", data.date);
        for (const [label, days] of [["Today", 0], ["Tomorrow", 1], ["+7 days", 7]]) {
            button(next.wrap, label, () =>
                next.control.val(frappe.datetime.add_days(data.date, days)).trigger("input"));
        }
        const notes = bind(add(detail, "textarea", "", "form-control").attr({
            rows: 2, maxlength: 4000, "aria-label": __("Remarks")
        }), "notes");
        const hint = add(detail, "small");
        const actions = add(detail, "div", "", "pr-links");
        button(actions, "Save", () => submit(false));
        const advance = button(actions, "Save & next", () => submit(true))
            .removeClass("btn-default").addClass("btn-primary");
        const cancel = button(actions, "Cancel", () => {
            if (saving || revision !== version) return;
            drafts.delete(row.name);
            Object.assign(draft, defaults);
            method.val(defaults.method);
            amount.control.val("");
            next.control.val(defaults.next);
            notes.val("");
            update();
        });
        const outcomes = ["No Response", "Call Again Later", "Promise to Pay",
            "Payment Received", "Payment Dispute", "Payment Refused", "Other"];
        const buttons = new Map();
        for (const outcome of outcomes) {
            if (outcome === "Promise to Pay" && !data.can_create_commitment) continue;
            buttons.set(outcome, button(choices, outcome, () => {
                draft.outcome = outcome;
                drafts.set(row.name, draft);
                update();
            }));
        }
        update = () => {
            for (const [value, btn] of buttons) btn.attr("aria-pressed", draft.outcome === value);
            const promise = draft.outcome === "Promise to Pay";
            amount.wrap.toggle(promise);
            next.caption.text(promise ? __("Promise & follow-up date") : __("Next follow-up"));
            notes.attr("placeholder", draft.outcome === "Other" ? __("Describe the conversation")
                : __("Optional note · The selected outcome is recorded automatically"));
            hint.text(draft.outcome === "Payment Received"
                ? __("Reported only. Verify the Payment Entry in ERPNext. This does not post a receipt.") : "");
            actions.find("button").prop("disabled", saving || !buttons.has(draft.outcome));
            cancel.prop("disabled", saving || !drafts.has(row.name));
            advance.toggle(rows.length > 1);
        };
        update();

        // The one-step service rejects an additional promise on an active plan.
        return function blockPromise() {
            const promise = buttons.get("Promise to Pay");
            if (!promise) return;
            promise.prop("disabled", true).attr("title", __("Existing promise on file"));
            if (draft.outcome === "Promise to Pay") draft.outcome = "";
            update();
            add(choices, "small", __("An active promise is already on file."));
        };

        function submit(move) {
            if (saving || version !== revision || !buttons.has(draft.outcome)) return;
            const promise = draft.outcome === "Promise to Pay";
            if (!draft.next || !next.control[0].checkValidity()) return frappe.msgprint(__("Choose a valid date."));
            if (promise && (!draft.amount || !amount.control[0].checkValidity())) {
                return frappe.msgprint(__("Enter a positive amount within the outstanding balance."));
            }
            if (draft.outcome === "Other" && !draft.notes.trim()) return frappe.msgprint(__("Enter remarks."));
            const target = rows[rows.indexOf(row) + 1] || rows[0];
            saving = true;
            update();
            panelCall({
                method: "payment_recovery.followup.record_followup",
                type: "POST", freeze: true,
                args: {
                    recovery_account: row.name, contact_method: draft.method,
                    outcome: draft.outcome, next_followup_date: draft.next,
                    remarks: draft.notes.trim() || (draft.outcome === "Payment Received"
                        ? "Payment reported, pending accounting verification." : draft.outcome),
                    promised_amount: promise ? draft.amount : 0,
                    promised_date: promise ? draft.next : null
                },
                callback({message}) {
                    if (!message?.followup) return;
                    drafts.delete(row.name);
                    if (version === revision) {
                        if (move) selected = target.name;
                        current = null;
                        detail.empty().text(__("Saved. Refreshing…"));
                        ++revision;
                    }
                    frappe.show_alert({message: __("Follow-up saved"), indicator: "green"});
                    reload();
                },
                always() {
                    saving = false;
                    update();
                }
            });
        }
    }

    return {host, render, invalidate() { current = null; }};
};
