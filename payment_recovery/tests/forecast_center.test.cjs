// Site-free regressions: node --test payment_recovery/tests/forecast_center.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,
    '../payment_recovery/page/recovery_forecast_center/recovery_forecast_center.js'), 'utf8');
const deferred = () => {
    let resolve, reject;
    const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    return {promise, resolve, reject};
};
function setup({serverDate, browserDate} = {}) {
    const elements = [];
    class Element {
        constructor(markup = '') {
            this.markup = markup; this.value = ''; this.props = {}; this.attrs = {};
            this.events = {}; this.children = []; this[0] = this; this.attached = true;
            elements.push(this);
        }
        on(event, callback) { this.events[event] = callback; return this; }
        trigger(event) { return this.events[event]?.({target: this}); }
        find(selector) { return this.children.find(e => e.selector === selector) ||
            Object.assign(new Element(), {selector, parent: this}); }
        html(value) { this.value = value; return this; }
        text(value) { this.value = value; return this; }
        empty() { this.value = ''; return this; }
        appendTo(parent) { parent.children.push(this); return this; }
        append(value) { this.children.push(value); return this; }
        attr(key, value) { this.attrs[key] = value; return this; }
        prop(key, value) { if (arguments.length === 1) return this.props[key]; this.props[key] = value; return this; }
        val(value) { if (!arguments.length) return this.selected || ''; this.selected = value; return this; }
        addClass() { return this; } toggleClass() { return this; } css() { return this; }
        hide() { return this; } show() { return this; }
    }
    const alerts = [], errors = [], confirmations = [], calls = [], dateMath = [];
    const frappe = {
        pages: {'recovery-forecast-center': {}},
        ui: {make_app_page: () => ({main: new Element()})},
        utils: {escape_html: String},
        boot: {server_date: serverDate},
        datetime: {get_today: () => browserDate || '2026-01-01',
            add_days: (date, days) => {dateMath.push({date, days}); return '2025-12-01';}},
        call: args => { const d = deferred(); calls.push({...d, ...args}); return d.promise; },
        confirm: (...args) => confirmations.push(args),
        show_alert: value => alerts.push(value), msgprint: value => errors.push(value),
        set_route: () => {}
    };
    // The shared selector has its own HTTP/browser coverage; drive its callback
    // synchronously here to retain deterministic page request lifecycle tests.
    const window = {payment_recovery_ui: {companySelector(options) {
        const load = () => options.onChange({company: 'Synthetic Default', is_default: true});
        load();
        return {reload: load};
    }}};
    const context = vm.createContext({frappe, window, $: value => value instanceof Element ? value : new Element(value),
        __: value => value, format_currency: String, setTimeout,
        document: {documentElement: {contains: element => element.attached}}});
    const Center = vm.runInContext(source + '\nPaymentRecoveryForecastCenter;', context);
    const wrapper = new Element();
    const center = new Center(wrapper);
    return {center, wrapper, calls, elements, alerts, errors, confirmations, dateMath, frappe};
}
async function ready(s) {
    s.calls[0].resolve({message: {enabled: true, can_manage: true, snapshots: true, targets: false}});
    await new Promise(resolve => setImmediate(resolve));
    return s;
}
test('forecast chart releases resize observers before replacement and cached-page hide', async () => {
    const s = await ready(setup());
    const events = [];
    s.frappe.Chart = class {
        constructor(parent, options) {
            assert.equal(options.animate, false);
            assert.equal(options.disableEntryAnimation, true);
            events.push('create');
        }
        destroy() { events.push('destroy'); }
    };
    const html = s.center.content.html.bind(s.center.content);
    s.center.content.html = value => { events.push('replace'); return html(value); };
    const data = {summary: {}, daily: []};
    s.center.render_forecast(data);
    s.center.render_forecast(data);
    assert.deepEqual(events, ['replace', 'create', 'destroy', 'replace', 'create']);
    s.wrapper.trigger('hide');
    assert.equal(events.at(-1), 'destroy');
    assert.equal(s.center.chart, null);
    s.wrapper.trigger('hide');
    assert.equal(events.filter(event => event === 'destroy').length, 2);
});
for (const action of ['refresh', 'company', 'error']) {
    test(`forecast ${action} releases the previous chart before clearing its content`, async () => {
        const s = await ready(setup());
        let destroyed = false;
        s.center.chart = {destroy() { destroyed = true; }};
        const html = s.center.content.html.bind(s.center.content);
        const empty = s.center.content.empty.bind(s.center.content);
        s.center.content.html = value => { assert.ok(destroyed); return html(value); };
        s.center.content.empty = () => { assert.ok(destroyed); return empty(); };
        if (action === 'company') s.center.select_company(null);
        else if (action === 'error') s.center.show_error();
        else {
            const pending = s.center.refresh();
            s.calls.at(-1).resolve({message: {status: 'DISABLED'}});
            await pending;
        }
        assert.ok(destroyed);
        assert.equal(s.center.chart, null);
    });
}
test('performance uses the server day when the browser calendar is already tomorrow', async () => {
    const s = await ready(setup({serverDate: '2026-12-05', browserDate: '2026-12-06'}));
    s.center.tab = 'Performance';
    const pending = s.center.refresh();
    const request = s.calls.at(-1);
    assert.equal(request.args.to_date, '2026-12-05');
    assert.equal(s.dateMath.at(-1).date, '2026-12-05');
    request.resolve({message: {status: 'DISABLED'}});
    await pending;
});
test('cached company figures clear while fresh permission metadata is pending', async () => {
    const s = await ready(setup());
    s.center.content.html('Synthetic cached private company figures');
    s.center.companyPicker.reload = () => {};
    s.wrapper.trigger('hide');
    s.wrapper.trigger('show');
    assert.equal(s.center.content.value, '');
    assert.equal(s.center.config, undefined);
    assert.match(s.center.status.value, /Loading permitted companies/);
});
for (const reject of [false, true]) {
    test(`configuration ${reject ? 'failure' : 'success'} ignored across cached hide/show`, async () => {
        const s = setup();
        s.wrapper.trigger('hide');
        s.wrapper.trigger('show');
        assert.equal(s.calls.length, 2);
        if (reject) s.calls[0].reject(Error('offline'));
        else s.calls[0].resolve({message: {horizon: 90}});
        await new Promise(resolve => setImmediate(resolve));
        assert.equal(s.center.config, undefined);
        assert.equal(s.center.content.value, '');
    });
}
for (const tab of ['Forecast', 'Recovery Plan', 'Performance', 'History']) {
    for (const reject of [false, true]) {
        test(`${tab}: stale ${reject ? 'error' : 'response'} cannot mutate attached cached page`, async () => {
            const s = await ready(setup());
            s.center.tab = tab;
            const pending = s.center.refresh();
            const old = s.calls.at(-1);
            s.wrapper.trigger('hide');
            s.wrapper.trigger('show');
            const loading = s.center.content.value;
            if (reject) old.reject(Error('offline'));
            else old.resolve({message: {status: 'DISABLED'}});
            await pending;
            assert.equal(s.center.content.value, loading);
            assert.equal(s.center.active, true);
        });
    }
}
test('newer horizon response wins over older response while active', async () => {
    const s = await ready(setup());
    const rendered = [];
    s.center.render_forecast = data => rendered.push(data.id);
    const old = s.center.refresh(), oldCall = s.calls.at(-1);
    s.center.days = 7;
    const fresh = s.center.refresh(), freshCall = s.calls.at(-1);
    freshCall.resolve({message: {id: 'fresh'}}); await fresh;
    oldCall.resolve({message: {id: 'old'}}); await old;
    assert.deepEqual(rendered, ['fresh']);
});
test('controls have accessible names and disabled targets clear previous content', async () => {
    const s = await ready(setup());
    s.center.render_plan({recovery_plan: []});
    const history = s.center.render_history(s.center.sequence);
    s.calls.at(-1).resolve({message: []}); await history;
    for (const label of ['Forecast horizon', 'Search recovery plan customers', 'Forecast snapshot']) {
        assert.ok(s.elements.some(e => e.attrs['aria-label'] === label), label);
    }
    s.center.render_targets();
    assert.equal(s.center.content.value, 'Recovery targets are disabled.');
});
for (const reject of [false, true]) {
    test(`accuracy and retention ${reject ? 'errors' : 'responses'} ignored after hide`, async () => {
        const s = await ready(setup());
        const history = s.center.render_history(s.center.sequence);
        s.calls.at(-1).resolve({message: []}); await history;
        const retention = s.elements.find(e => e.value === 'Preview Retention');
        const preview = retention.trigger('click');
        const previewCall = s.calls.at(-1);
        const output = s.center.content;
        const evaluation = s.center.evaluate_history_snapshot('synthetic', output);
        const evaluationCall = s.calls.at(-1);
        s.wrapper.trigger('hide');
        const values = s.elements.map(e => e.value);
        for (const call of [previewCall, evaluationCall]) {
            if (reject) call.reject(Error('offline'));
            else call.resolve({message: {status: 'DISABLED'}});
        }
        await Promise.all([preview, evaluation]);
        assert.deepEqual(s.elements.map(e => e.value), values);
    });
}
for (const outcome of ['CREATED', 'ALREADY_EXISTS', 'DISABLED', 'reject', 'null']) {
    test(`snapshot ${outcome}: single submission, honest feedback, unlock`, async () => {
        const s = await ready(setup());
        await s.center.save_snapshot(); await s.center.save_snapshot();
        assert.equal(s.confirmations.length, 1);
        const confirm = s.confirmations[0][1];
        const pending = confirm();
        const call = s.calls.at(-1);
        const count = s.calls.length;
        await confirm();
        assert.equal(s.calls.length, count);
        if (outcome === 'reject') call.reject(Error('offline'));
        else call.resolve({message: outcome === 'null' ? null : {status: outcome}});
        await pending;
        assert.equal(s.center.saving, false);
        assert.equal(s.center.saveButton.prop('disabled'), false);
        assert.equal(s.alerts.length, ['CREATED', 'ALREADY_EXISTS'].includes(outcome) ? 1 : 0);
        assert.equal(s.errors.length, s.alerts.length ? 0 : 1);
    });
}
test('cancel unlocks save; navigation before confirmation prevents write', async () => {
    const s = await ready(setup());
    await s.center.save_snapshot(); s.confirmations[0][2]();
    assert.equal(s.center.saving, false);
    await s.center.save_snapshot();
    s.wrapper.trigger('hide'); s.wrapper.trigger('show');
    const count = s.calls.length;
    await s.confirmations[1][1]();
    assert.equal(s.calls.length, count);
    assert.equal(s.center.saving, false);
});
test('save completing off-page suppresses feedback and permits retry on return', async () => {
    const s = await ready(setup());
    await s.center.save_snapshot();
    const pending = s.confirmations[0][1]();
    const call = s.calls.at(-1);
    s.wrapper.trigger('hide'); s.wrapper.trigger('show');
    call.reject(Error('offline')); await pending;
    assert.deepEqual(s.errors, []); assert.deepEqual(s.alerts, []);
    await s.center.save_snapshot(); assert.equal(s.confirmations.length, 2);
});

test('current load failure is visible and a subsequent refresh recovers', async () => {
    const s = await ready(setup());
    const failed = s.center.refresh();
    s.calls.at(-1).reject(Error('offline')); await failed;
    assert.match(s.center.content.value, /Unable to load forecast/);
    const retry = s.center.refresh();
    s.calls.at(-1).resolve({message: {status: 'DISABLED'}}); await retry;
    assert.equal(s.center.content.value, 'Forecasting is disabled.');
});

test('snapshot conflict retries a complete request and returns duplicate success', async () => {
    const s = await ready(setup());
    const pending = s.center.call('snapshots.save_forecast_snapshot', {days:7});
    s.calls.at(-1).reject({responseJSON:{exc_type:'QueryDeadlockError'}});
    await new Promise(resolve => setTimeout(resolve, 180));
    const retry = s.calls.at(-1);
    assert.equal(retry.method, 'payment_recovery.forecasting.snapshots.save_forecast_snapshot');
    assert.equal(retry.args.days, 7);
    retry.resolve({message:{status:'ALREADY_EXISTS',snapshot:'synthetic'}});
    assert.equal((await pending).snapshot, 'synthetic');
});

test('company switch discards the old currency response and sends explicit new company', async () => {
    const s = await ready(setup());
    const rendered = [];
    s.center.render_forecast = data => rendered.push(data.currency);
    const pending = s.center.refresh();
    const oldCall = s.calls.at(-1);
    assert.equal(oldCall.args.company, 'Synthetic Default');
    s.center.select_company({company: 'Synthetic USD', is_default: false});
    const config = s.calls.at(-1);
    assert.equal(config.args.company, 'Synthetic USD');
    config.resolve({message: {enabled: true, currency: 'USD'}});
    await new Promise(resolve => setImmediate(resolve));
    const fresh = s.calls.at(-1);
    fresh.resolve({message: {currency: 'USD'}});
    await new Promise(resolve => setImmediate(resolve));
    oldCall.resolve({message: {currency: 'PKR'}});
    await pending;
    assert.deepEqual(rendered, ['USD']);
});

test('company switch before snapshot confirmation prevents writing in either company', async () => {
    const s = await ready(setup());
    await s.center.save_snapshot();
    s.center.select_company({company: 'Synthetic USD', is_default: false});
    const count = s.calls.length;
    await s.confirmations[0][1]();
    assert.equal(s.calls.length, count);
    assert.equal(s.center.saving, false);
});

test('company switch during conflict backoff cancels automatic snapshot replay', async () => {
    const s = await ready(setup());
    const pending = s.center.call('snapshots.save_forecast_snapshot', {days: 7});
    const rejected = assert.rejects(pending);
    s.calls.at(-1).reject({responseJSON: {exc_type: 'QueryDeadlockError'}});
    await new Promise(resolve => setImmediate(resolve));
    s.center.select_company({company: 'Synthetic USD', is_default: false});
    const count = s.calls.length;
    await rejected;
    assert.equal(s.calls.length, count);
});

for (const failure of [Error('network'), {responseJSON:{exc_type:'PermissionError'}}]) {
    test(`snapshot does not replay unconfirmed failure: ${failure.message || 'permission'}`, async () => {
        const s = await ready(setup());
        const pending = s.center.call('snapshots.save_forecast_snapshot', {days:7});
        const count = s.calls.length;
        s.calls.at(-1).reject(failure);
        await assert.rejects(pending);
        assert.equal(s.calls.length, count);
    });
}

test('snapshot conflict retries are bounded', async () => {
    const s = await ready(setup());
    const conflict = {responseJSON:{exc_type:'QueryTimeoutError'}};
    const pending = s.center.call('snapshots.save_forecast_snapshot', {days:7});
    const rejected = assert.rejects(pending);
    s.calls.at(-1).reject(conflict);
    await new Promise(resolve => setTimeout(resolve, 180));
    s.calls.at(-1).reject(conflict);
    await new Promise(resolve => setTimeout(resolve, 330));
    s.calls.at(-1).reject(conflict);
    await rejected;
});
