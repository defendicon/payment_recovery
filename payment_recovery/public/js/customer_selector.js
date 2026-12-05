
/* Reusable permission-aware customer autocomplete. */

window.payment_recovery_ui = window.payment_recovery_ui || {};

/* Each controller owns its company selection. No process-wide or browser-wide
 * mutable company changes can retarget another page's requests or dialogs. */
window.payment_recovery_ui.companySelector = function(options) {
    const $ = window.jQuery;
    const host = $('<label>').addClass('pr-company-picker').css({
        display: 'inline-flex', flexDirection: 'column', gap: '4px',
        maxWidth: '100%', marginBottom: '10px'
    }).appendTo(options.parent);
    $('<span>').text(__('Company')).appendTo(host);
    const select = $('<select>').addClass('form-control').attr('aria-label', __('Recovery company'))
        .css({maxWidth: '100%', width: '360px'}).appendTo(host);
    const status = $('<span>').attr('role', 'status').addClass('text-muted').appendTo(host);
    let rows = [], selected = null, sequence = 0, destroyed = false;

    function choose(value) {
        selected = rows.find(row => row.company === value) || null;
        select.val(selected?.company || '');
        options.onChange(selected, rows);
    }

    async function reload(requestedCompany) {
        const request = ++sequence;
        const previous = (typeof requestedCompany === 'string' && requestedCompany)
            || selected?.company || options.company;
        select.prop('disabled', true);
        status.text(__('Loading companies...'));
        try {
            const response = await frappe.call({method: 'payment_recovery.configuration.api.get_companies', type: 'GET'});
            if (destroyed || request !== sequence) return;
            const data = response.message || {};
            options.onMetadata?.(data);
            rows = Array.isArray(data.companies) ? data.companies : [];
            select.empty();
            $('<option>').val('').text(__('Select company')).appendTo(select);
            rows.forEach(row => $('<option>').val(row.company)
                .text(row.company + ' (' + row.currency + ')').appendTo(select));
            // A revoked/explicit unavailable identity must never silently fall
            // back. A first visit may choose the permitted default/first entry.
            const value = previous || data.default_company || rows[0]?.company;
            status.text(rows.length ? '' : __('No permitted recovery companies.'));
            select.prop('disabled', !rows.length);
            choose(value);
        } catch (error) {
            if (destroyed || request !== sequence) return;
            rows = [];
            select.empty();
            status.text(__('Unable to load permitted companies.'));
            choose(null);
        }
    }
    select.on('change', () => choose(select.val()));
    const controller = {reload, select, getValue: () => selected,
        destroy() { destroyed = true; ++sequence; host.remove(); }};
    controller.ready = reload();
    return controller;
};

window.payment_recovery_ui.customerSelector = function(options) {

    const $ = window.jQuery;

    const host = $("<div>")
        .addClass("pr-customer-picker")
        .appendTo(options.parent);

    const shell = $("<div>")
        .addClass("pr-picker-shell")
        .appendTo(host);

    $("<span>")
        .addClass("pr-picker-icon")
        .attr("aria-hidden", "true")
        .text("⌕")
        .appendTo(shell);

    const listId = "pr-customer-list-" +
        Math.random().toString(36).slice(2);

    const input = $("<input>")
        .attr({
            type: "text",
            role: "combobox",
            autocomplete: "off",
            maxlength: 140,
            "aria-label": __("Customer"),
            "aria-autocomplete": "list",
            "aria-expanded": "false",
            "aria-controls": listId,
            placeholder: __("Search customer...")
        })
        .appendTo(shell);

    const clear = $("<button>")
        .attr({
            type: "button",
            title: __("Clear customer"),
            "aria-label": __("Clear customer")
        })
        .text("×")
        .appendTo(shell);

    const toggle = $("<button>")
        .attr({
            type: "button",
            title: __("Select customer"),
            "aria-label": __("Select customer"),
            "aria-controls": listId,
            "aria-expanded": "false"
        })
        .text("⌄")
        .appendTo(shell);

    const menu = $("<div>")
        .addClass("pr-picker-menu")
        .hide()
        .appendTo(host);

    const list = $("<div>")
        .attr({
            id: listId,
            role: "listbox",
            "aria-label": __("Customers")
        })
        .appendTo(menu);

    const status = $("<div>")
        .addClass("pr-picker-status")
        .attr("role", "status")
        .appendTo(menu);

    const more = $("<button>")
        .attr("type", "button")
        .addClass("pr-picker-more")
        .text(__("Load more customers"))
        .hide()
        .appendTo(menu);

    let rows = [];
    let selected = null;
    let currentPage = 1;
    let hasMore = false;
    let loading = false;
    let opened = false;
    let sequence = 0;
    let activeIndex = -1;
    let timer = null;

    function invalidate() {

        clearTimeout(timer);
        sequence++;
        loading = false;
        host.removeClass("pr-picker-loading");
    }

    function close() {

        invalidate();

        opened = false;

        menu.hide();

        input.attr({
            "aria-expanded": "false"
        }).removeAttr("aria-activedescendant");

        toggle.attr("aria-expanded", "false");

        input.val(selected ? selected.label : "");
    }

    function show() {

        opened = true;

        menu.show();

        input.attr("aria-expanded", "true");

        toggle.attr("aria-expanded", "true");
    }

    function setValue(value, label) {

        selected = value ? {
            value: value,
            label: label || value
        } : null;

        close();
    }

    function choose(row) {

        setValue(row.name, row.customer_name || row.name);

        options.onSelect(row.name, row);
    }

    function render() {

        list.empty();

        input.removeAttr("aria-activedescendant");

        rows.forEach((row, index) => {

            const item = $("<div>")
                .addClass("pr-picker-option")
                .attr({
                    id: listId + "-" + index,
                    role: "option",
                    "aria-selected":
                        index === activeIndex ? "true" : "false"
                })
                .toggleClass(
                    "pr-picker-active",
                    index === activeIndex
                )
                .on("mousedown", event => event.preventDefault())
                .on("click", () => choose(row))
                .appendTo(list);

            $("<strong>")
                .text(row.customer_name || row.name)
                .appendTo(item);

            const details = [
                (row.customer_id || row.name) !== row.customer_name
                    ? (row.customer_id || row.name) : "",
                row.mobile_no || "",
                row.email_id || "",
                row.tax_id
                    ? __("Tax ID") + ": " + row.tax_id : "",
                row.disabled ? __("Disabled") : ""
            ].filter(Boolean);

            if (details.length) {

                $("<small>")
                    .text(details.join(" · "))
                    .appendTo(item);
            }
        });

        more.toggle(hasMore && !loading);

        if (activeIndex >= 0 && rows[activeIndex]) {

            input.attr(
                "aria-activedescendant",
                listId + "-" + activeIndex
            );
        }
    }

    function fetchPage(append = false) {

        if (!opened || loading) return;

        if (append && !hasMore) return;

        const request = ++sequence;

        loading = true;

        host.addClass("pr-picker-loading");

        more.hide();

        status.text(__("Searching customers..."));

        const nextPage = append ? currentPage + 1 : 1;

        options.search({
            search: String(input.val() || "").trim(),
            page: nextPage,
            page_size: 20
        }, result => {

            if (request !== sequence || !opened) return;

            loading = false;

            host.removeClass("pr-picker-loading");

            const records = Array.isArray(result.records)
                ? result.records : [];

            const existing = new Set(
                append ? rows.map(row => row.name) : []
            );

            if (!append) {

                rows = [];
                activeIndex = -1;
            }

            records.forEach(row => {

                if (!existing.has(row.name)) {

                    rows.push(row);

                    existing.add(row.name);
                }
            });

            currentPage = nextPage;

            hasMore = Boolean(result.has_next);

            render();

            status.text(
                rows.length
                    ? ""
                    : __("No matching customers")
            );

        }, () => {

            if (request !== sequence || !opened) return;

            loading = false;

            hasMore = false;

            host.removeClass("pr-picker-loading");

            more.hide();

            status.text(
                __("Customer search failed. Try again.")
            );
        });
    }

    function queueSearch(immediate = false) {

        invalidate();

        rows = [];
        currentPage = 1;
        hasMore = false;
        activeIndex = -1;

        show();

        render();

        menu.scrollTop(0);

        status.text(__("Searching customers..."));

        if (immediate) {

            fetchPage();

        } else {

            timer = setTimeout(fetchPage, 300);
        }
    }

    function open() {

        if (opened) return;

        input.val("");

        queueSearch(true);
    }

    input.on("focus click", open);

    input.on("input", function(event) {

        if (event.originalEvent?.isComposing) return;

        queueSearch();
    });

    input.on("compositionend", () => queueSearch());

    input.on("keydown", function(event) {

        if (event.isComposing ||
            event.originalEvent?.isComposing) return;

        if (event.key === "Escape") {

            event.preventDefault();

            close();

            return;
        }

        if (event.key === "Tab") {

            close();

            return;
        }

        if (
            event.key === "ArrowDown" ||
            event.key === "ArrowUp"
        ) {

            event.preventDefault();

            if (!opened) {

                open();

                return;
            }

            if (!rows.length) return;

            if (event.key === "ArrowDown") {

                activeIndex = Math.min(
                    rows.length - 1,
                    activeIndex + 1
                );

            } else {

                activeIndex = Math.max(
                    0,
                    activeIndex - 1
                );
            }

            render();

            document.getElementById(
                listId + "-" + activeIndex
            )?.scrollIntoView({
                block: "nearest"
            });

            return;
        }

        if (event.key === "Enter" && opened) {

            event.preventDefault();

            if (loading || !rows.length) return;

            choose(rows[Math.max(0, activeIndex)]);
        }
    });

    clear.on("click", function() {

        setValue(null);

        options.onClear();

        input.trigger("focus");

        open();
    });

    toggle.on("click", function() {

        if (opened) {

            close();

        } else {

            input.trigger("focus");

            open();
        }
    });

    more.on("click", () => fetchPage(true));

    menu.on("scroll", function() {

        if (
            this.scrollTop + this.clientHeight
            >= this.scrollHeight - 45
        ) {

            fetchPage(true);
        }
    });

    const outside = event => {

        if (
            opened &&
            !host[0].contains(event.target)
        ) {

            close();
        }
    };

    document.addEventListener("pointerdown", outside);

    const styleId = "pr-customer-picker-styles";

    if (!document.getElementById(styleId)) {

        const style = document.createElement("style");

        style.id = styleId;

        style.textContent = `
            .pr-customer-picker {
                position: relative;
                flex: 0 1 380px;
                width: 380px;
                max-width: 100%;
                min-width: 0;
            }

            .pr-customer-picker .pr-picker-shell {
                display: flex;
                align-items: center;
                gap: 6px;
                min-height: 42px;
                padding: 0 9px;
                background: var(--control-bg, var(--card-bg));
                border: 1px solid var(--border-color);
                border-radius: 9px;
            }

            .pr-customer-picker .pr-picker-shell:focus-within {
                border-color: var(--primary);
                box-shadow: 0 0 0 2px var(--border-color);
            }

            .pr-customer-picker input[role="combobox"] {
                flex: 1 1 auto;
                min-width: 0;
                width: 100%;
                padding: 8px 2px !important;
                margin: 0;
                border: 0 !important;
                outline: none !important;
                box-shadow: none !important;
                background: transparent !important;
                color: var(--text-color);
            }

            .pr-customer-picker .pr-picker-icon {
                color: var(--text-muted);
                font-size: 23px;
            }

            .pr-customer-picker button {
                color: var(--text-color);
                border: 0;
                background: transparent;
                cursor: pointer;
                border-radius: 5px;
            }

            .pr-customer-picker .pr-picker-shell button {
                font-size: 20px;
                padding: 2px 5px;
            }

            .pr-customer-picker .pr-picker-menu {
                position: absolute;
                z-index: 1050;
                top: calc(100% + 5px);
                left: 0;
                right: 0;
                overflow-y: auto;
                max-height: 320px;
                padding: 5px;
                background: var(--card-bg);
                color: var(--text-color);
                border: 1px solid var(--border-color);
                border-radius: 9px;
                box-shadow: 0 8px 24px rgba(0,0,0,.12);
            }

            .pr-customer-picker .pr-picker-option {
                padding: 10px 12px;
                cursor: pointer;
                border-radius: 6px;
                overflow-wrap: anywhere;
            }

            .pr-customer-picker .pr-picker-option:hover,
            .pr-customer-picker .pr-picker-active {
                background: var(--control-bg);
            }

            .pr-customer-picker .pr-picker-option strong,
            .pr-customer-picker .pr-picker-option small {
                display: block;
            }

            .pr-customer-picker .pr-picker-option small {
                margin-top: 3px;
                color: var(--text-muted);
                font-size: 11px;
            }

            .pr-customer-picker .pr-picker-status {
                color: var(--text-muted);
                font-size: 12px;
                padding: 8px;
            }

            .pr-customer-picker .pr-picker-status:empty {
                display: none;
            }

            .pr-customer-picker .pr-picker-more {
                width: 100%;
                padding: 9px;
                border-top: 1px solid var(--border-color);
            }
        `;

        document.head.appendChild(style);
    }

    return {
        input,
        close,
        setValue,
        refresh() {
            if (opened) queueSearch(true);
        },
        destroy() {
            close();
            document.removeEventListener(
                "pointerdown", outside
            );
            host.remove();
        }
    };
};


/* Shared compact record search controls. */
window.payment_recovery_ui = window.payment_recovery_ui || {};
window.payment_recovery_ui.recordSearch = function(input, options = {}) {
    const $ = window.jQuery;
    if (input.parent().hasClass("pr-record-search")) return input;
    const shell = $("<div>").addClass("pr-record-search");
    input.before(shell);
    $("<span>").addClass("pr-record-search-icon")
        .attr("aria-hidden", "true").text("⌕").appendTo(shell);
    input.appendTo(shell).attr({type: "search", autocomplete: "off", maxlength: 140})
        .attr("aria-label", input.attr("aria-label") || input.attr("placeholder") || __("Search"))
        .css({flex: "1 1 auto", width: "100%", minWidth: 0, maxWidth: "none"});
    const clear = $("<button>").attr({type: "button", title: __("Clear search"),
        "aria-label": __("Clear search")}).text("×").appendTo(shell);
    clear.on("click", () => {
        if (input.prop("disabled")) return;
        input.val("").trigger("input").trigger("focus");
    });
    const styleId = "pr-record-search-styles";
    if (!document.getElementById(styleId)) {
        $("<style>").attr("id", styleId).text(`
            .pr-record-search {
                display:flex; align-items:center; gap:6px;
                flex:0 1 320px; width:320px; max-width:100%; min-width:0;
                min-height:42px; padding:0 9px; box-sizing:border-box;
                background:var(--control-bg,var(--card-bg));
                border:1px solid var(--border-color); border-radius:9px;
            }
            .pr-record-search:focus-within {border-color:var(--primary);}
            .pr-record-search .pr-record-search-icon {font-size:23px;color:var(--text-muted);}
            .pr-record-search input[type="search"] {
                flex:1 1 auto!important; min-width:0!important; width:100%!important;
                max-width:none!important; margin:0!important; padding:8px 2px!important;
                border:0!important; outline:0!important; box-shadow:none!important;
                background:transparent!important; color:var(--text-color);
                appearance:none!important;
            }
            .pr-record-search input::-webkit-search-cancel-button {appearance:none;}
            .pr-record-search button {background:transparent;border:0;color:var(--text-color);
                cursor:pointer;font-size:20px;padding:2px 5px;border-radius:5px;}
            .pr-record-search button:focus-visible {outline:2px solid var(--primary);}
        `).appendTo(document.head);
    }
    if (options.width) shell.css({width: options.width, flexBasis: options.width});
    return input;
};

window.payment_recovery_ui.liveSearch = function(input, callback, options = {}) {
    let timer;
    const run = () => {
        clearTimeout(timer);
        if (!input[0].isConnected || !input.is(":visible")) return;
        callback();
    };
    const queue = () => {
        clearTimeout(timer);
        if (options.invalidate) options.invalidate();
        timer = setTimeout(run, options.delay ?? 300);
    };
    input.on("input.prLive", event => {
        if (!event.originalEvent?.isComposing) queue();
    }).on("compositionend.prLive", queue).on("keydown.prLive", event => {
        if (event.key === "Enter" && !event.originalEvent?.isComposing) {
            event.preventDefault(); run();
        }
    });
    return {cancel: () => clearTimeout(timer)};
};
