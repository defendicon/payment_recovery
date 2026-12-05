frappe.pages["recovery-forecast-center"].on_page_load = function(wrapper) {
    new PaymentRecoveryForecastCenter(wrapper);
};

class PaymentRecoveryForecastCenter {
    constructor(wrapper) {
        this.page = frappe.ui.make_app_page({
            parent: wrapper,
            title: __("Recovery Forecast Center"),
            single_column: true
        });

        this.days = 30;
        this.tab = "Forecast";
        this.sequence = 0;
        this.active = true;
        // Desk caches hidden wrappers in the DOM; attachment alone is insufficient.
        $(wrapper).on("hide", () => {
            this.active = false;
            ++this.sequence;
            this.destroy_chart();
        }).on("show", () => {
            if (this.active) return;
            this.active = true;
            // Reauthorize before exposing a cached company's figures again.
            ++this.sequence;
            delete this.config;
            this.content.empty();
            this.toolbar.empty();
            this.tabs.empty();
            this.status.text(__('Loading permitted companies...'));
            this.companyPicker.reload();
        });

        this.root = $(`
            <div class="pr-forecast-center">
                <div class="pr-fc-company"></div>
                <div class="pr-fc-toolbar"></div>
                <div class="pr-fc-status"></div>
                <div class="pr-fc-tabs"></div>
                <div class="pr-fc-content"></div>
            </div>
        `).appendTo(this.page.main);

        this.toolbar = this.root.find(".pr-fc-toolbar");
        this.status = this.root.find(".pr-fc-status");
        this.tabs = this.root.find(".pr-fc-tabs");
        this.content = this.root.find(".pr-fc-content");

        this.companyPicker = window.payment_recovery_ui.companySelector({
            parent: this.root.find('.pr-fc-company'),
            onChange: row => this.select_company(row)
        });
    }

    select_company(row) {
        ++this.sequence;
        this.destroy_chart();
        this.company = row?.company;
        this.companyIsDefault = Boolean(row?.is_default);
        delete this.config;
        this.content.empty();
        this.toolbar.empty();
        this.tabs.empty();
        this.status.empty();
        if (row && this.active) this.initialize();
        else this.show_error();
    }

    escape(value) {
        return frappe.utils.escape_html(String(value ?? ""));
    }

    money(value) {
        return this.escape(format_currency(
            Number(value || 0),
            this.config?.currency
        ));
    }

    async call(method, args = {}) {
        const company = this.company;
        // Each HTTP attempt owns a fresh transaction. Never retry an unknown
        // network failure: only a confirmed, rolled-back database conflict on
        // the idempotent snapshot endpoint is safe to replay automatically.
        for (let attempt = 0; ; attempt++) {
            try {
                const response = await frappe.call({
                    method: "payment_recovery.forecasting." + method,
                    type: method === 'snapshots.save_forecast_snapshot' ? 'POST' : 'GET',
                    args: {...args, company}
                });
                return response.message;
            } catch (error) {
                const conflict = ["QueryDeadlockError", "QueryTimeoutError"]
                    .includes(error?.responseJSON?.exc_type);
                if (method !== "snapshots.save_forecast_snapshot" ||
                    !conflict || attempt >= 2 || !this.active || company !== this.company) throw error;
                await new Promise(resolve => setTimeout(resolve, 150 * (attempt + 1)));
                if (!this.active || company !== this.company) throw error;
            }
        }
    }

    is_current(request) {
        return this.active && request === this.sequence;
    }

    async initialize() {
        const request = ++this.sequence;
        try {
            const config = await this.call(
                "api.get_forecast_configuration"
            );

            if (!this.is_current(request)) return;
            this.config = config;
            this.days = Number(this.config.horizon || 30);

            this.make_toolbar();
            this.make_tabs();
            await this.refresh();

        } catch (error) {
            if (this.is_current(request)) this.show_error();
        }
    }

    show_error() {
        this.destroy_chart();
        this.content.html(`
            <div class="pr-fc-empty">
                ${__("Unable to load forecast. Check permissions and configuration.")}
            </div>
        `);
    }

    make_toolbar() {
        this.toolbar.empty();

        const horizon = $(`
            <select class="form-control pr-fc-horizon">
                <option value="7">7 Days</option>
                <option value="15">15 Days</option>
                <option value="30">30 Days</option>
                <option value="60">60 Days</option>
                <option value="90">90 Days</option>
            </select>
        `).attr("aria-label", __("Forecast horizon")).appendTo(this.toolbar);

        if (![7, 15, 30, 60, 90].includes(this.days)) {
            horizon.append(
                $("<option>")
                    .val(this.days)
                    .text(this.days + " Days")
            );
        }

        horizon.val(String(this.days));

        horizon.on("change", () => {
            this.days = Number(horizon.val());
            this.refresh();
        });

        $("<button class='btn btn-default btn-sm'>")
            .text(__("Refresh"))
            .appendTo(this.toolbar)
            .on("click", () => this.refresh());

        if (this.config.can_manage) {
            $("<button class='btn btn-default btn-sm'>")
                .text(__("Settings"))
                .appendTo(this.toolbar)
                .on("click", () => {
                    if (this.companyIsDefault) frappe.set_route('Form', 'Payment Recovery Settings');
                    else frappe.set_route('Form', 'Recovery Company Settings', this.company);
                });

            if (
                this.config.enabled &&
                this.config.snapshots
            ) {
                this.saveButton = $("<button class='btn btn-primary btn-sm'>")
                    .text(__("Save Forecast"))
                    .appendTo(this.toolbar)
                    .on("click", () => this.save_snapshot());
            }
        }
    }

    make_tabs() {
        this.tabs.empty();

        const names = [
            "Forecast",
            "Recovery Plan",
        ];

        if (this.config.can_manage) {
            names.push(
                "Targets",
                "Performance",
                "History"
            );
        }

        names.forEach(name => {
            $("<button class='pr-fc-tab'>")
                .text(__(name))
                .toggleClass("active", this.tab === name)
                .appendTo(this.tabs)
                .on("click", () => {
                    this.tab = name;
                    this.make_tabs();
                    this.refresh();
                });
        });
    }

    async refresh() {
        if (!this.active) return;
        const request = ++this.sequence;

        this.destroy_chart();
        this.content.html(
            `<div class="pr-fc-empty">${__("Loading...")}</div>`
        );

        this.status.text(
            this.config.enabled
                ? __("Forecasting enabled")
                : __("Forecasting disabled — management preview")
        );

        try {
            if (
                this.tab === "Forecast" ||
                this.tab === "Recovery Plan"
            ) {
                if (!this.config.enabled && !this.config.can_manage) {
                    this.content.text(__("Forecasting is disabled."));
                    return;
                }

                const method = this.config.enabled
                    ? "api.get_forecast"
                    : "api.preview_forecast";

                const data = await this.call(method, {
                    days: this.days
                });

                if (!this.is_current(request)) return;

                if (!data || data.status === "DISABLED") {
                    this.content.text(__("Forecasting is disabled."));
                    return;
                }

                this.data = data;

                if (this.tab === "Forecast") {
                    this.render_forecast(data);
                } else {
                    this.render_plan(data);
                }

            } else if (this.tab === "Targets") {

                this.render_targets();

            } else if (this.tab === "Performance") {

                await this.render_performance(request);

            } else if (this.tab === "History") {

                await this.render_history(request);
            }

        } catch (error) {
            if (this.is_current(request)) {
                this.show_error();
            }
        }
    }

    metric(label, value, description = "") {
        return `
            <div class="pr-fc-metric">
                <div class="pr-fc-label">${this.escape(label)}</div>
                <div class="pr-fc-value">${this.money(value)}</div>
                <div class="pr-fc-description">${this.escape(description)}</div>
            </div>
        `;
    }

    table(headers, rows) {
        return `
            <div class="pr-fc-table-wrap">
                <table class="table table-bordered pr-fc-table">
                    <thead>
                        <tr>
                            ${headers.map(h =>
                                `<th>${this.escape(h)}</th>`
                            ).join("")}
                        </tr>
                    </thead>
                    <tbody>
                        ${rows.map(row =>
                            `<tr>${row.map(cell =>
                                `<td>${cell}</td>`
                            ).join("")}</tr>`
                        ).join("")}
                    </tbody>
                </table>
                ${rows.length ? "" :
                    `<div class="pr-fc-empty">${__("No records")}</div>`
                }
            </div>
        `;
    }

    destroy_chart() {
        // Charts retain ResizeObserver/window listeners after jQuery removes
        // their SVG. Release them before replacing content or hiding Desk pages.
        const chart = this.chart;
        this.chart = null;
        if (chart) chart.destroy();
    }

    render_forecast(data) {
        this.destroy_chart();
        const s = data.summary;

        this.content.html(`
            <div class="pr-fc-period">
                ${this.escape(data.from_date)} —
                ${this.escape(data.to_date)}
            </div>

            <div class="pr-fc-metrics">
                ${this.metric(
                    __("Combined Projection"),
                    s.combined_projection,
                    __("Gross promises plus estimates")
                )}
                ${this.metric(
                    __("Committed"),
                    s.committed
                )}
                ${this.metric(
                    __("Scheduled"),
                    s.scheduled
                )}
                ${this.metric(
                    __("Behavioral Estimate"),
                    s.behavioral_estimate,
                    __("Not guaranteed")
                )}
                ${this.metric(
                    __("Overdue Backlog"),
                    s.overdue_backlog
                )}
                ${this.metric(
                    __("Actual Receipts"),
                    s.actual_receipts
                )}
            </div>

            <div class="pr-fc-panel">
                <h5>${__("Daily Committed and Scheduled Receipts")}</h5>
                <div class="pr-fc-chart"></div>
            </div>

            <div class="pr-fc-panel">
                <h5>${__("Daily Forecast")}</h5>
                ${this.table(
                    [
                        __("Date"),
                        __("Committed"),
                        __("Scheduled"),
                        __("Gross Expected"),
                        __("Actual")
                    ],
                    data.daily.map(row => [
                        this.escape(row.date),
                        this.money(row.committed),
                        this.money(row.scheduled),
                        this.money(row.gross_expected),
                        this.money(row.actual)
                    ])
                )}
            </div>

            <div class="pr-fc-panel">
                <h5>${__("Behavioral Estimates")}</h5>
                ${this.table(
                    [
                        __("Customer"),
                        __("Outstanding"),
                        __("Estimate"),
                        __("Payment Days"),
                        __("Confidence")
                    ],
                    (data.behavioral?.customers || []).map(row => [
                        this.escape(row.customer_name || row.customer),
                        this.money(row.outstanding),
                        this.money(row.estimated_receipts),
                        this.escape(row.payment_days),
                        this.escape(row.confidence)
                    ])
                )}
            </div>
        `);

        // Phase 5 company financial reconciliation

        const reconciliation = data.reconciliation || {};

        if (Array.isArray(reconciliation.customers)) {

            const flagged = reconciliation.customers.filter(
                row => row.review_required
            );

            const panel = $("<div>")
                .addClass("pr-fc-panel");

            $("<h5>")
                .text(__("Financial Reconciliation"))
                .appendTo(panel);

            $("<div>")
                .addClass("pr-fc-metrics")
                .html(
                    this.metric(
                        __("Gross Projection"),
                        s.combined_projection
                    )
                    +
                    this.metric(
                        __("Balance-Capped Projection"),
                        reconciliation.balance_capped_projection,
                        __("Capped by live receivables")
                    )
                    +
                    this.metric(
                        __("Excess Payment Promises"),
                        reconciliation.total_excess_promises
                    )
                )
                .appendTo(panel);

            $("<p>")
                .addClass(
                    flagged.length
                        ? "text-warning"
                        : "text-muted"
                )
                .text(
                    __("Customers requiring review")
                    + ": " + flagged.length
                )
                .appendTo(panel);

            if (flagged.length) {

                panel.append(this.table(
                    [
                        __("Customer"),
                        __("Live Outstanding"),
                        __("Total Promises"),
                        __("Excess Promises"),
                        __("Recoverable Overdue Cap")
                    ],
                    flagged.map(row => [
                        this.escape(row.customer),
                        this.money(row.outstanding),
                        this.money(row.total_promises),
                        this.money(row.excess_promises),
                        this.money(row.recoverable_overdue_cap)
                    ])
                ));
            }

            $("<p>")
                .addClass("text-muted")
                .text(__(
                    "Gross promises remain unchanged. "
                    + "Balance-capped projection is not "
                    + "a guaranteed cash forecast."
                ))
                .appendTo(panel);

            const metrics = this.content.find(
                ".pr-fc-metrics"
            ).first();

            panel.insertAfter(metrics);
        }

        if (frappe.Chart) {
            this.chart = new frappe.Chart(
                this.content.find(".pr-fc-chart")[0],
                {
                    data: {
                        labels: data.daily.map(r => r.date),
                        datasets: [
                            {
                                name: __("Committed"),
                                values: data.daily.map(r => r.committed)
                            },
                            {
                                name: __("Scheduled"),
                                values: data.daily.map(r => r.scheduled)
                            }
                        ]
                    },
                    type: "bar",
                    height: 240,
                    // Native SMIL entry animation temporarily detaches the SVG;
                    // a simultaneous mobile resize otherwise redraws that node.
                    animate: false,
                    disableEntryAnimation: true,
                    colors: ["#2563eb", "#14b8a6"],
                    barOptions: { stacked: 1 }
                }
            );
        }
    }

    render_plan(data) {
        this.content.html(`
            <div class="pr-fc-panel">
                <h5>${__("Priority Recovery Plan")}</h5>
                <div class="pr-fc-search-wrap"></div>
                <div class="pr-fc-plan-table"></div>
            </div>
        `);

        const rows = data.recovery_plan || [];

        const render = (term = "") => {
            term = term.toLowerCase();

            const filtered = rows.filter(row =>
                [
                    row.customer_name,
                    row.customer,
                    row.priority,
                    row.assigned_user,
                    row.recommended_action
                ].some(value =>
                    String(value || "").toLowerCase().includes(term)
                )
            );

            this.content.find(".pr-fc-plan-table").html(
                this.table(
                    [
                        __("Customer"),
                        __("Priority"),
                        __("Outstanding"),
                        __("Overdue"),
                        __("Promised"),
                        __("Estimate"),
                        __("Recommended Action")
                    ],
                    filtered.map(row => [
                        this.escape(row.customer_name || row.customer),
                        this.escape(row.priority),
                        this.money(row.outstanding),
                        this.money(row.overdue),
                        this.money(row.committed),
                        this.money(row.estimated),
                        this.escape(row.recommended_action)
                    ])
                )
            );
        };

        $("<input class='form-control pr-fc-search'>")
            .attr("placeholder", __("Search customers..."))
            .attr("aria-label", __("Search recovery plan customers"))
            .appendTo(this.content.find(".pr-fc-search-wrap"))
            .on("input", event => render(event.target.value));

        render();
    }

    render_targets() {
        if (!this.config.targets) {
            this.content.text(__("Recovery targets are disabled."));
            return;
        }
        this.content.html(`
            <div class="pr-fc-panel">
                <h5>${__("Recovery Targets")}</h5>
                <p class="text-muted">
                    ${__("Manage company, officer and customer recovery targets.")}
                </p>
                <button class="btn btn-default btn-sm pr-open-targets">
                    ${__("Target Register")}
                </button>
            </div>
        `);

        this.content.find(".pr-open-targets").on("click", () => {
            frappe.set_route("List", "Recovery Target");
        });
    }

    async render_performance(request) {
        const end = frappe.boot?.server_date || frappe.datetime.get_today();
        const result = await this.call(
            "targets.get_performance",
            {
                from_date: frappe.datetime.add_days(
                    end,
                    -(this.days - 1)
                ),
                to_date: end
            }
        );

        if (!this.is_current(request)) return;

        if (result.status === "DISABLED") {
            this.content.text(
                __("Recovery target performance is disabled.")
            );
            return;
        }

        this.content.html(`
            <div class="pr-fc-metrics">
                ${this.metric(
                    __("Actual Receipts"),
                    result.total_actual_receipts
                )}
            </div>
            <div class="pr-fc-panel">
                <h5>${__("Officer Performance")}</h5>
                <p class="text-muted">
                    ${this.escape(result.attribution)}
                </p>
                ${this.table(
                    [__("Officer"), __("Actual Receipts")],
                    result.officers.map(row => [
                        this.escape(row.assigned_user),
                        this.money(row.actual_receipts)
                    ])
                )}
            </div>
            <div class="pr-fc-panel">
                <h5>${__("Target Achievement")}</h5>
                ${this.table(
                    [
                        __("Scope"),
                        __("Target"),
                        __("Due to Date"),
                        __("Actual"),
                        __("Shortfall"),
                        __("Achievement")
                    ],
                    result.targets.map(row => [
                        this.escape(row.scope),
                        this.money(row.period_target),
                        this.money(row.target_to_date),
                        this.money(row.actual_receipts),
                        this.money(row.shortfall_to_date),
                        this.escape(
                            row.achievement_percent == null
                                ? "—"
                                : row.achievement_percent + "%"
                        )
                    ])
                )}
            </div>
        `);
    }

    async render_history(request) {
        const result = await this.call(
            "snapshots.list_forecast_snapshots"
        );

        if (!this.is_current(request)) return;

        if (!Array.isArray(result)) {
            this.content.text(__("Forecast history is disabled."));
            return;
        }

        this.content.html(`
            <div class="pr-fc-panel">
                <h5>${__("Forecast History")}</h5>
                ${this.table(
                    [
                        __("Forecast Date"),
                        __("From"),
                        __("To"),
                        __("Projection"),
                        __("Customers")
                    ],
                    result.map(row => [
                        this.escape(row.forecast_date),
                        this.escape(row.from_date),
                        this.escape(row.to_date),
                        this.money(row.projected_amount),
                        this.escape(row.customer_count)
                    ])
                )}
            </div>
        `);

        // Phase 5 snapshot evaluation controls

        const controls = $("<div>")
            .addClass("pr-fc-toolbar")
            .appendTo(this.content);

        const selector = $("<select>")
            .attr("aria-label", __("Forecast snapshot"))
            .addClass("form-control")
            .css("max-width", "320px")
            .appendTo(controls);

        $("<option>")
            .val("")
            .text(__("Select forecast snapshot"))
            .appendTo(selector);

        result.forEach(row => {

            $("<option>")
                .val(row.name)
                .text(
                    row.forecast_date
                    + " | "
                    + row.from_date
                    + " — "
                    + row.to_date
                )
                .appendTo(selector);
        });

        const accuracy = $("<div>")
            .addClass("pr-fc-panel")
            .hide()
            .appendTo(this.content);

        const evaluate = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-default btn-sm")
            .text(__("Evaluate Accuracy"))
            .prop("disabled", true)
            .appendTo(controls);

        selector.on("change", () => {

            evaluate.prop("disabled", !selector.val());
            accuracy.empty().hide();
        });

        evaluate.on("click", async () => {

            const name = selector.val();

            if (!name || !this.is_current(request) || evaluate.prop("disabled")) return;

            evaluate.prop("disabled", true);
            selector.prop("disabled", true);

            try {

                accuracy.show();

                await this.evaluate_history_snapshot(
                    name, accuracy
                );

            } finally {

                if (this.is_current(request)) {
                    selector.prop("disabled", false);
                    evaluate.prop("disabled", !selector.val());
                }
            }
        });

        const retention = $("<div>")
            .addClass("pr-fc-panel")
            .appendTo(this.content);

        $("<h5>")
            .text(__("Snapshot Retention"))
            .appendTo(retention);

        const retentionStatus = $("<p>")
            .addClass("text-muted")
            .appendTo(retention);

        const retentionButton = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-default btn-sm")
            .text(__("Preview Retention"))
            .appendTo(retention);

        retentionButton.on("click", async () => {
            if (!this.is_current(request) || retentionButton.prop("disabled")) return;

            retentionButton.prop("disabled", true);

            try {

                const policy = await this.call(
                    "retention.get_retention_preview"
                );

                if (
                    !this.is_current(request) ||
                    !document.documentElement.contains(
                        retention[0]
                    )
                ) return;

                retentionStatus.text(
                    __("Retention days") + ": "
                    + policy.retention_days
                    + " | "
                    + __("Automatic deletion") + ": "
                    + (
                        policy.retention_enabled
                            ? __("Enabled")
                            : __("Disabled")
                    )
                    + " | "
                    + __("Eligible snapshots in batch") + ": "
                    + policy.eligible_in_batch
                );

            } catch (error) {

                if (this.is_current(request)) {
                    retentionStatus.text(__("Unable to preview retention."));
                }

            } finally {

                if (this.is_current(request)) retentionButton.prop("disabled", false);
            }
        });

    }

    // Phase 5 forecast accuracy controller

    async evaluate_history_snapshot(name, output) {

        if (!name) return;

        const request = this.sequence;

        const attached = () =>
            this.is_current(request) &&
            document.documentElement.contains(output[0]);

        output.empty().text(
            __("Evaluating forecast accuracy...")
        );

        try {

            const data = await this.call(
                "snapshots.evaluate_snapshot",
                {name: name}
            );

            if (!attached()) return;

            output.empty();

            if (!data || data.status === "DISABLED") {

                output.text(
                    __("Snapshot evaluation is disabled.")
                );

                return;
            }

            $("<h5>")
                .text(__("Forecast Accuracy"))
                .appendTo(output);

            $("<p>")
                .addClass("text-muted")
                .text(
                    data.period_completed
                        ? __("Completed forecast period")
                        : __("Forecast period still in progress")
                )
                .appendTo(output);

            const cards = $("<div>")
                .addClass("pr-fc-metrics")
                .appendTo(output);

            const metrics = [
                [__("Saved Gross Projection"), data.projected],
                [__("Actual Receipts"), data.actual]
            ];

            if (data.balance_capped_projection != null) {

                metrics.push([
                    __("Saved Capped Projection"),
                    data.balance_capped_projection
                ]);
            }

            if (data.period_completed) {

                metrics.push([
                    __("Forecast Error"),
                    data.forecast_error
                ]);

                metrics.push([
                    __("Absolute Error"),
                    data.absolute_error
                ]);

                if (data.capped_forecast_error != null) {

                    metrics.push([
                        __("Capped Forecast Error"),
                        data.capped_forecast_error
                    ]);
                }
            }

            metrics.forEach(([label, value]) => {

                cards.append(
                    this.metric(label, value)
                );
            });

            $("<p>")
                .text(
                    __("Realization") + ": "
                    + (
                        data.realization_percent == null
                            ? "—"
                            : data.realization_percent + "%"
                    )
                )
                .appendTo(output);

        } catch (error) {

            if (attached()) {

                output.text(
                    __("Unable to evaluate this forecast.")
                );
            }
        }
    }

    async save_snapshot() {
        if (this.saving || !this.active) return;
        this.saving = true;
        this.saveButton?.prop("disabled", true);
        const request = this.sequence;
        const days = this.days;
        const release = () => {
            this.saving = false;
            this.saveButton?.prop("disabled", false);
        };
        let submitted = false;
        try {
            frappe.confirm(
                __("Save the current forecast as an immutable snapshot?"),
                async () => {
                    if (submitted) return;
                    submitted = true;
                    try {
                        if (!this.is_current(request)) return;
                        const result = await this.call(
                            "snapshots.save_forecast_snapshot", {days}
                        );
                        if (!this.is_current(request)) return;
                        if (!["CREATED", "ALREADY_EXISTS"].includes(result?.status)) {
                            throw new Error("Unexpected snapshot save result");
                        }
                        frappe.show_alert({
                            message: result.status === "ALREADY_EXISTS"
                                ? __("Forecast snapshot already exists")
                                : __("Forecast saved"),
                            indicator: "green"
                        });
                    } catch (error) {
                        if (this.is_current(request)) {
                            frappe.msgprint(__("Unable to save forecast. Please try again."));
                        }
                    } finally {
                        release();
                    }
                },
                release
            );
        } catch (error) {
            release();
            if (this.is_current(request)) {
                frappe.msgprint(__("Unable to save forecast. Please try again."));
            }
        }
    }
}
