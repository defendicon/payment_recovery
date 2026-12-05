frappe.pages['recovery-communication-center'].on_page_load = function(wrapper) {
    wrapper.pr_communication = new RecoveryCommunicationCenter(wrapper);
};

frappe.pages['recovery-communication-center'].on_page_show = function(wrapper) {
    wrapper.pr_communication?.consumeRoute();
};

class RecoveryCommunicationCenter {
    constructor(wrapper) {
        this.page = frappe.ui.make_app_page({parent: wrapper, title: __('Recovery Communication Center'), single_column: true});
        this.active = true;
        this.sequence = 0;
        this.start = 0;
        this.customer = null;
        this.root = $('<div>').addClass('pr-ui-surface pr-forecast-center').appendTo(this.page.main);
        const toolbar = $('<div>').addClass('pr-fc-toolbar').appendTo(this.root);
        this.status = $('<p>').attr('role','status').appendTo(this.root);
        this.content = $('<div>').appendTo(this.root);
        this.picker = window.payment_recovery_ui.customerSelector({parent: toolbar,
            search: (args,success,failure) => this.call('center.search_customers',args).then(success,failure),
            onSelect: customer => {
                this.customer = customer; this.commitment = null; this.start = 0; this.refresh();
            },
            onClear: () => { this.customer = null; this.commitment = null; this.start = 0; this.refresh(); }
        });
        $('<button>').attr('type','button').addClass('btn btn-default btn-sm').text(__('Refresh'))
            .on('click',() => this.refresh()).appendTo(toolbar);
        [['Status',['','Draft','Initiated','Queued','Sending','Unknown','Failed','Sent','Delivered','Acknowledged','Cancelled','Suppressed']],
         ['Channel',['','WhatsApp','SMS','Email','Internal ToDo']]].forEach(([label,values]) => {
            const select=$('<select>').attr('aria-label',__(label)).addClass('form-control input-sm').appendTo(toolbar);
            values.forEach(value => $('<option>').val(value).text(value ? __(value) : __('All {0}',[__(label)])).appendTo(select));
            select.on('change',() => { this[label==='Status' ? 'statusFilter' : 'channel']=select.val(); this.start=0; this.refresh(); });
        });
        $(wrapper).on('hide',() => { this.active = false; ++this.sequence; this.dialog?.hide(); }).on('show',() => {
            if (!this.active) { this.active = true; this.reloadCompanies(); }
        });
        this.companyPicker = window.payment_recovery_ui.companySelector({parent: this.root,
            onChange: row => {
                if (!this.active) return;
                ++this.sequence;
                this.company = row?.company;
                this.customer = this.pendingCustomer || null;
                this.commitment = this.pendingCommitment || null;
                this.pendingCustomer = this.pendingCommitment = null;
                this.picker.close();
                this.picker.setValue(this.customer, this.customer);
                this.start = 0;
                this.refresh();
            }
        });
        $(wrapper).on('hide', () => {
            this.pendingCustomer = this.customer;
            this.pendingCommitment = this.commitment;
            this.content.empty();
            this.company = null;
        });
        this.consumeRoute();
    }

    reloadCompanies(company) {
        ++this.sequence;
        this.dialog?.hide();
        this.company = null;
        this.content.empty();
        this.picker.close();
        this.picker.setValue(null);
        this.status.text(__('Loading permitted companies...'));
        return this.companyPicker.reload(company);
    }

    consumeRoute() {
        const route = frappe.route_options || {};
        if (!route.communication_customer && !route.company) return;
        this.pendingCustomer = route.communication_customer || null;
        this.pendingCommitment = route.communication_commitment || null;
        const company = route.company;
        delete route.company;
        delete route.communication_customer; delete route.communication_commitment;
        this.reloadCompanies(company);
    }

    async call(method,args={}) {
        const company = this.company;
        if (!company || !this.active) throw new Error('No active recovery company');
        const response = await frappe.call({method: 'payment_recovery.communication.' + method,
            args: {...args, company}});
        if (!this.active || company !== this.company) throw new Error('Recovery company changed');
        return response.message;
    }

    async refresh() {
        const sequence = ++this.sequence;
        this.dialog?.hide();
        const current = () => this.active && sequence === this.sequence && document.documentElement.contains(this.root[0]);
        this.status.text(__('Loading communications...'));
        this.content.empty();
        if (!this.company || !this.active) return;
        try {
            const data = await this.call('center.get_center',{customer:this.customer,start:this.start,status:this.statusFilter,channel:this.channel});
            if (!current()) return;
            if (data.status === 'DISABLED') {
                this.status.text(__('Recovery communication is disabled.'));
                if (data.can_manage) $('<button>').addClass('btn btn-default btn-sm').text(__('Communication Policies'))
                    .on('click',() => frappe.set_route('List','Recovery Communication Policy')).appendTo(this.content);
                return;
            }
            this.status.text(__('Manual compose links do not confirm delivery.'));
            if (this.customer && data.can_record && data.recovery_account) {
                $('<button>').attr('type','button').addClass('btn btn-primary btn-sm').text(__('Create Message Draft'))
                    .on('click',() => this.draft(data,sequence)).appendTo(this.content);
                $('<button>').attr('type','button').addClass('btn btn-default btn-sm').text(__('Record Contact Consent'))
                    .on('click',() => this.contact(data.recovery_account,sequence)).appendTo(this.content);
                if (data.escalation_enabled && data.escalation_rules?.length) $('<button>').attr('type','button')
                    .addClass('btn btn-default btn-sm').text(__('Open Escalation'))
                    .on('click',() => this.escalate(data,sequence)).appendTo(this.content);
            }
            this.table(__('Recent Messages'),data.messages,
                ['customer','channel','status','masked_destination','created_on'],'Recovery Communication Message');
            const nav = $('<div>').addClass('pr-fc-toolbar').appendTo(this.content);
            if (this.start) $('<button>').attr('type','button').text(__('Previous')).addClass('btn btn-default btn-sm')
                .on('click',() => { this.start = Math.max(0,this.start-20); this.refresh(); }).appendTo(nav);
            if (data.has_more) $('<button>').attr('type','button').text(__('Next')).addClass('btn btn-default btn-sm')
                .on('click',() => { this.start += 20; this.refresh(); }).appendTo(nav);
            this.table(__('Open Escalations (up to 50)'),data.escalations,
                ['customer','status','assigned_to','due_on','sla_breached'],'Recovery Escalation');
            if (data.can_manage) ['Recovery Communication Policy','Recovery Communication Template','Recovery Communication Rule','Recovery Escalation Rule'].forEach(type => {
                $('<button>').attr('type','button').addClass('btn btn-default btn-sm').text(__(type))
                    .on('click',() => frappe.set_route('List',type)).appendTo(this.content);
            });
        } catch (error) {
            if (current()) this.status.text(__('Unable to load communications. Check access and retry.'));
        }
    }

    table(title,rows,fields,doctype) {
        $('<h5>').text(title).appendTo(this.content);
        if (!rows?.length) { $('<p>').text(__('No records.')).appendTo(this.content); return; }
        const container = $('<div>').css('overflow-x','auto').appendTo(this.content);
        const table = $('<table>').addClass('table table-bordered table-sm').appendTo(container);
        const head = $('<tr>').appendTo($('<thead>').appendTo(table));
        fields.forEach(field => $('<th>').text(__(field.replaceAll('_',' '))).appendTo(head));
        $('<th>').text(__('Record')).appendTo(head);
        const body = $('<tbody>').appendTo(table);
        rows.forEach(row => {
            const tr = $('<tr>').appendTo(body);
            fields.forEach(field => $('<td>').text(String(row[field] ?? '')).appendTo(tr));
            $('<button>').attr('type','button').addClass('btn btn-default btn-xs').text(__('Open'))
                .on('click',() => frappe.set_route('Form',doctype,row.name)).appendTo($('<td>').appendTo(tr));
        });
    }

    escalate(data,sequence) {
        let previewSequence=0;
        const dialog=window.payment_recovery_ui.makeDialog({title:__('Open Escalation'),fields:[
            {fieldname:'rule',label:__('Escalation Rule'),fieldtype:'Select',reqd:1,
                default:data.escalation_rules[0].name,
                options:data.escalation_rules.map(row => ({value:row.name,label:`${row.title} (${row.event_type})`}))},
            {fieldname:'reference',label:__('Eligible Source Reference'),fieldtype:'Select',reqd:1,options:[]},
            {fieldname:'preview',fieldtype:'HTML'},
            {fieldname:'reason',label:__('Escalation reason'),fieldtype:'Small Text',reqd:1}
        ],primary_action_label:__('Open'),primary_action:async values => {
            if (!this.active || sequence!==this.sequence) { dialog.hide(); return; }
            dialog.get_primary_btn().prop('disabled',true);
            try {
                const result=await this.call('escalation.open_escalation',{recovery_account:data.recovery_account,
                    rule:values.rule,reference:values.reference,reason:values.reason});
                dialog.hide();
                if (this.active && sequence===this.sequence) frappe.set_route('Form','Recovery Escalation',result.escalation);
            } finally { dialog.get_primary_btn().prop('disabled',false); }
        }});
        dialog.fields_dict.rule.df.onchange=async () => {
            const current=++previewSequence;
            const selected=dialog.get_value('rule');
            dialog.get_primary_btn().prop('disabled',true);
            dialog.set_df_property('reference','options',[]);dialog.set_value('reference','');
            if (!data.escalation_rules.some(row => row.name===selected)) {
                dialog.fields_dict.preview.$wrapper.text(__('Choose an escalation rule.'));
                return;
            }
            dialog.fields_dict.preview.$wrapper.text(__('Loading eligible escalation conditions...'));
            try {
                const result=await this.call('escalation.preview_escalation',{
                    recovery_account:data.recovery_account,rule:selected});
                if (!this.active || sequence!==this.sequence || current!==previewSequence) return;
                const references=(result.candidates || []).map(row => row.reference);
                dialog.set_df_property('reference','options',references);
                dialog.set_value('reference',references[0] || '');
                dialog.fields_dict.preview.$wrapper.text(references.length ? __('Select a verified source condition.') : __('No eligible source condition.'));
                dialog.get_primary_btn().prop('disabled',!references.length);
            } catch (error) {
                if (this.active && sequence===this.sequence && current===previewSequence) {
                    dialog.fields_dict.preview.$wrapper.text(__('Unable to preview this escalation rule.'));
                }
            }
        };
        this.dialog=dialog;dialog.show();
        if (!dialog.get_value('rule')) dialog.set_value('rule',data.escalation_rules[0].name);
        else dialog.fields_dict.rule.df.onchange();
    }

    contact(account,sequence) {
        const dialog=window.payment_recovery_ui.makeDialog({title:__('Record Contact Consent'),fields:[
            {fieldname:'channel',label:__('Channel'),fieldtype:'Select',options:['WhatsApp','SMS','Email'],default:'WhatsApp',reqd:1},
            {fieldname:'contact_field',label:__('Native Customer Contact Field'),fieldtype:'Select',
                options:['mobile_no','custom_secondary_mobile_number'],default:'mobile_no',reqd:1},
            {fieldname:'consented',label:__('Explicit consent confirmed'),fieldtype:'Check',default:0},
            {fieldname:'opted_out',label:__('Customer opted out'),fieldtype:'Check',default:0},
            {fieldname:'reason',label:__('Consent / opt-out evidence'),fieldtype:'Small Text',reqd:1}
        ],primary_action_label:__('Record'),primary_action:async values => {
            if (!this.active || sequence!==this.sequence) { dialog.hide(); return; }
            dialog.get_primary_btn().prop('disabled',true);
            try {
                const result=await this.call('service.record_contact',{recovery_account:account,...values});
                dialog.hide();
                if (this.active && sequence===this.sequence) frappe.show_alert({message:__('Contact consent recorded: {0}',[result.masked_destination]),indicator:'green'});
            } finally { dialog.get_primary_btn().prop('disabled',false); }
        }});
        dialog.fields_dict.channel.df.onchange=() => {
            const email=dialog.get_value('channel')==='Email';
            dialog.set_df_property('contact_field','options',email ? ['email_id'] : ['mobile_no','custom_secondary_mobile_number']);
            dialog.set_value('contact_field',email ? 'email_id' : 'mobile_no');
        };
        this.dialog=dialog;
        dialog.show();
    }

    draft(data,sequence) {
        if (!data.templates?.length) { frappe.msgprint(__('No approved manual templates are available.')); return; }
        const account = data.recovery_account;
        const dialog = window.payment_recovery_ui.makeDialog({title:__('Create Message Draft'),fields:[
            {fieldname:'template',label:__('Approved Template'),fieldtype:'Select',reqd:1,default:data.templates[0].name,
                options:data.templates.map(row => ({value:row.name,label:`${row.title} (${row.channel}, ${row.language})`}))},
            {fieldname:'preview',fieldtype:'HTML'}
        ],primary_action_label:__('Save Draft'),primary_action:async values => {
            if (!this.active || sequence !== this.sequence) { dialog.hide(); return; }
            const button = dialog.get_primary_btn(); button.prop('disabled',true);
            try {
                const result = await this.call('service.create_manual_draft',{
                    recovery_account:account,template:values.template,request_id:requestId,commitment:this.commitment});
                dialog.hide();
                if (this.active && sequence === this.sequence) frappe.set_route('Form','Recovery Communication Message',result.message);
            } catch (error) {
                if (this.active && sequence === this.sequence) frappe.msgprint(__('Unable to save the message draft. Check consent and template approval.'));
            } finally { button.prop('disabled',false); }
        }});
        // Keep one identity through a retried submission after an uncertain response.
        const requestId = Array.from(window.crypto.getRandomValues(new Uint8Array(16)), value => value.toString(16).padStart(2,'0')).join('');
        dialog.fields_dict.template.df.onchange = async () => {
            const selected = dialog.get_value('template');
            const selectedSequence = ++previewSequence;
            if (!data.templates.some(row => row.name===selected)) {
                dialog.fields_dict.preview.$wrapper.text(__('Choose an approved template.'));
                return;
            }
            dialog.fields_dict.preview.$wrapper.text(__('Loading preview...'));
            try {
                const result = await this.call('service.preview_manual',{recovery_account:account,template:selected,commitment:this.commitment});
                if (this.active && sequence === this.sequence && selectedSequence === previewSequence) {
                    dialog.fields_dict.preview.$wrapper.css('white-space','pre-wrap').text(result.body);
                }
            } catch (error) {
                if (selectedSequence === previewSequence) dialog.fields_dict.preview.$wrapper.text(__('Unable to preview this template.'));
            }
        };
        let previewSequence = 0;
        this.dialog=dialog;
        dialog.show();
        if (dialog.get_value('template')) dialog.fields_dict.template.df.onchange();
    }
}
