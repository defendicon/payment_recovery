frappe.pages["recovery-summary"].on_page_load = function(wrapper) {
    const page = frappe.ui.make_app_page({parent: wrapper, title: __("Recovery Summary"), single_column: true});
    wrapper.pr_summary = window.payment_recovery_ui.mountCompanyPage({wrapper, page, mount: mountSummary});

    function mountSummary(options) {
        const root = $("<section>").addClass("pr-ui-surface").appendTo(options.page.main);
        const filters = $("<div>").addClass("pr-toolbar").appendTo(root);
        const today = frappe.datetime.get_today();
        function date(label, value) {
            const field = $("<label>").text(__(label)).appendTo(filters);
            return $("<input>", {type:"date", max:today, class:"form-control"}).val(value).appendTo(field);
        }
        const start = date("From", today.slice(0, 8) + "01");
        const end = date("To", today);
        const officer = $("<select>", {class:"form-control", "aria-label":__("Officer")}).appendTo(filters);
        const output = $("<div>").appendTo(root);
        let generation = 0, data;
        officer.on("change", render);
        start.add(end).on("change", reload);

        function reload() {
            const request = ++generation;
            output.empty();
            if (!start.val() || !end.val() || start.val() > end.val() || end.val() > today) {
                output.text(__("Choose a valid report period ending today or earlier."));
                return;
            }
            output.text(__("Loading…"));
            officer.prop("disabled", true);
            window.payment_recovery_ui.panelRequest(options, options.isCurrent, {
                method: "payment_recovery.summary.get_summary", type: "GET",
                args: {from_date: start.val(), to_date: end.val()},
                callback({message}) {
                    if (request !== generation) return;
                    data = message;
                    const previous = officer.val();
                    officer.empty().prop("disabled", false);
                    $("<option>").val("").text(__("All officers")).appendTo(officer);
                    for (const id of new Set([...data.rows, ...data.activity].map(r => r.officer || "-"))) {
                        $("<option>").val(id).text(id === "-" ? __("Unassigned") : id).appendTo(officer);
                    }
                    officer.val(previous || "");
                    if (officer.val() === null) officer.val("");
                    render();
                },
                error() { if (request === generation) output.text(__("Unable to load report.")); }
            });
        }
        function render() {
            output.empty();
            const rows = data.rows.filter(r => !officer.val() || (r.officer || "-") === officer.val());
            const money = n => n == null ? "—" : format_currency(Number(n), data.currency);
            const sum = key => rows.reduce((total, r) => total + Math.round(Number(r[key]) * 100), 0) / 100;
            const cards = $("<div>").addClass("pr-summary").appendTo(output);
            for (const [title, value] of [
                ["Outstanding", money(sum("outstanding"))],
                ["Open promises", money(data.can_promise ? sum("promised") : null)],
                ["Receipts in period", money(data.can_pay ? sum("received") : null)],
                ["Missed follow-ups", rows.filter(r => r.missed).length]
            ]) {
                const card = $("<div>").text(__(title)).appendTo(cards);
                $("<strong>").text(value).appendTo(card);
            }
            $("<p>").text(__("Current assignments and balances. Dates filter submitted receipts and follow-ups. Receipts belong to customers, not individual officers.")).appendTo(output);
            for (const entry of data.activity) {
                if (officer.val() && entry.officer !== officer.val()) continue;
                $("<p>").text([entry.officer, entry.followups + " " + __("follow-ups"),
                    entry.promises + " " + __("new promises")].join(" · ")).appendTo(output);
            }
            if (!rows.length) return output.append($("<div>").text(__("No recovery accounts.")));
            const table = $("<table>").addClass("table").appendTo($("<div>").addClass("pr-table-wrap").appendTo(output));
            const head = $("<tr>").appendTo($("<thead>").appendTo(table));
            for (const col of ["Customer", "Current officer", "Outstanding", "Open promises", "Receipts", "Next follow-up"]) {
                $("<th>").text(__(col)).appendTo(head);
            }
            const body = $("<tbody>").appendTo(table);
            for (const r of rows) {
                const tr = $("<tr>").appendTo(body);
                for (const value of [r.name, r.officer || __("Unassigned"), money(r.outstanding),
                    money(r.promised), money(r.received)]) $("<td>").text(value).appendTo(tr);
                $("<td>").toggleClass("pr-missed", r.missed).text((r.missed ? __("Missed") + " · " : "") +
                    (r.due ? frappe.datetime.str_to_user(r.due) : "—")).appendTo(tr);
            }
        }
        return {reload};
    }
};
frappe.pages["recovery-summary"].on_page_show = wrapper => wrapper.pr_summary.reload();
