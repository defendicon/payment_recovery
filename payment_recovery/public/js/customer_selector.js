// Desk may open the bare workspace URL even when the sidebar default is a Page.
(function installRecoveryHome() {
    const home = "/desk/payment-recovery";
    const center = home + "/payment-recovery-center";
    const atHome = () => window.location.pathname.replace(/\/$/, "") === home;

    function openCenter() {
        if (!atHome()) return;
        frappe.route_flags = frappe.route_flags || {};
        frappe.route_flags.replace_route = true;
        frappe.set_route(center);
    }

    // A direct visit can precede Desk boot. Keep URL parameters and avoid a
    // blank workspace entry in history. In Desk, use its normal router.
    if (atHome()) {
        window.location.replace(center + window.location.search + window.location.hash);
        return;
    }
    function listen() {
        frappe.router.on("change", () => queueMicrotask(openCenter));
        openCenter();
    }
    if (window.frappe?.router?.on) listen();
    else $(document).one("app_ready", listen);
})();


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
