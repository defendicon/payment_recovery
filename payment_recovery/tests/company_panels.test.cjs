const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function setup() {
    const calls = [];
    const window = {};
    const frappe = {call: request => {calls.push(request); return Promise.resolve({});}};
    class Element {
        constructor() {this.children = []; this.events = {}; this.value = '';}
        appendTo(parent) {parent.children.push(this); return this;}
        empty() {this.children = []; this.value = ''; return this;}
        text(value) {this.value = value; return this;}
        on(event, callback) {this.events[event] = callback; return this;}
    }
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../public/js/workspace_panels.js'), 'utf8'),
        {window, frappe, __: value => value, $: value => value instanceof Element ? value : new Element()});
    return {ui: window.payment_recovery_ui, calls, Element, frappe};
}

test('embedded calls keep selected company and suppress detached success/error', () => {
    const {ui, calls} = setup();
    let current = true, successes = 0, errors = 0, completions = 0;
    ui.panelRequest({company: 'Synthetic USD'}, () => current,
        {args: {company: 'forged default', customer: 'Synthetic Customer'},
         callback() {successes++;}, error() {errors++;}, always() {completions++;}});
    assert.equal(calls[0].args.company, 'Synthetic USD');
    calls[0].callback({message: 'current'});
    assert.equal(successes, 1);
    current = false;
    calls[0].callback({message: 'late private figures'});
    calls[0].error(Error('late error'));
    calls[0].always();
    assert.equal(completions, 0, 'late cleanup must not reenable a new company action');
    assert.equal(successes, 1);
    // A promise-based panel receives a stale cancellation to settle its promise.
    assert.equal(errors, 1);
    ui.panelRequest({company: 'Synthetic USD'}, () => current,
        {type: 'POST', callback() {successes++;}});
    assert.equal(calls.length, 1, 'a stale panel cannot initiate a mutation');
});

test('retained embedded dialog cannot submit or reopen after company/customer/page switch', () => {
    const {ui} = setup();
    let current = true, mutations = 0, shown = 0, hidden = 0, registered;
    let definition;
    ui.makeDialog = options => {definition = options; return {show() {shown++;}, hide() {hidden++;}};};
    const dialog = ui.panelDialog({registerDialog: value => {registered = value;}}, () => current,
        {primary_action() {mutations++;}});
    assert.equal(dialog, registered);
    dialog.show();
    definition.primary_action();
    assert.equal(mutations, 1);
    current = false;
    dialog.show();
    definition.primary_action();
    assert.equal(mutations, 1);
    assert.equal(shown, 1);
    assert.equal(hidden, 1);
});

test('company page clears cached figures and revokes old controllers before metadata reload', () => {
    const {ui, Element, frappe} = setup();
    let selector, metadataReloads = [], reloads = 0, hidden = 0;
    ui.companySelector = options => {
        selector = options;
        return {reload: company => metadataReloads.push(company)};
    };
    const wrapper = new Element(), main = new Element(), mounts = [];
    const page = {main, clear_actions() {}, clear_inner_toolbar() {}, clear_menu() {}};
    const controller = ui.mountCompanyPage({wrapper, page, mount: options => {
        mounts.push(options);
        options.page.main.text('private financial figures');
        options.registerDialog({hide() {hidden++;}});
        return {reload() {reloads++;}};
    }});
    selector.onChange({company: 'Synthetic PKR', is_default: true});
    assert.equal(reloads, 1);
    assert.equal(mounts[0].isCurrent(), true);
    wrapper.events.hide();
    assert.equal(mounts[0].isCurrent(), false);
    assert.equal(mounts[0].page.main.value, '');
    assert.equal(hidden, 1);
    selector.onChange({company: 'late metadata'});
    assert.equal(mounts.length, 1);
    frappe.route_options = {company: 'Synthetic USD'};
    controller.reload();
    assert.equal(metadataReloads[0], 'Synthetic USD');
    assert.equal(mounts.length, 1, 'figures stay absent while reauthorization is pending');
    selector.onChange({company: 'Synthetic USD', is_default: false});
    assert.equal(mounts[1].company, 'Synthetic USD');
    assert.equal(mounts[1].isDefaultCompany, false);
    assert.equal(mounts[1].isCurrent(), true);
    assert.equal(mounts[0].isCurrent(), false);
});
