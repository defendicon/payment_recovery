"""Communication policy regressions: no site, database or actual messages."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import unittest

from payment_recovery.communication import policy as p


class CommunicationPolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 4, 18, 30, tzinfo=timezone.utc)

    def test_template_plain_text_english_and_roman_urdu(self):
        self.assertEqual(p.render_template('Dear {customer_name}, {currency} {outstanding}.',
            {'customer_name': '<Customer & Co>', 'currency': 'PKR', 'outstanding': '100.25'}),
            'Dear <Customer & Co>, PKR 100.25.')
        self.assertEqual(p.render_template('Adaigi ki tareekh {due_date}.',
            {'due_date': '2026-12-05'}), 'Adaigi ki tareekh 2026-12-05.')
        self.assertEqual(p.render_template('{{reference}} {company}', {'company':'QA'}), '{reference} QA')

    def test_template_rejects_attribute_index_format_conversion_and_unknown_fields(self):
        for value in ('{customer_name.__class__}', '{customer_name[0]}', '{}', '{0}',
                      '{outstanding:.2f}', '{outstanding!r}', '{password}', '{customer_name'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                p.validate_template(value)

    def test_context_requires_only_allowlisted_scalar_values_and_size_limits(self):
        for context in ({}, {'customer_name': []}, {'customer_name': 'a'*501},
                        {'customer_name':'A', 'secret':'hidden'}, {'customer_name':'A\x00B'}):
            with self.subTest(context=context), self.assertRaises(ValueError):
                p.render_template('{customer_name}', context)
        with self.assertRaises(ValueError):
            p.validate_template('a'*4001)

    def test_contact_validation_no_country_guess_or_mail_header_injection(self):
        self.assertEqual(p.normalize_destination('SMS', '+923001234567'), '+923001234567')
        self.assertEqual(p.normalize_destination('Email', 'qa@EXAMPLE.INVALID'), 'qa@example.invalid')
        for channel, value in [('SMS','03001234567'), ('SMS','+0123456789'), ('SMS','+1234'),
                ('Email','qa@example.invalid\r\nBcc: other@example.invalid'),
                ('Email','qa@example.invalid,other@example.invalid'),
                ('Email','qa..name@example.invalid'), ('Email','.qa@example.invalid'),
                ('Email','qa@-example.invalid'), ('Email','qa@example..invalid'),
                ('Email','QA <qa@example.invalid>'), ('Unsupported','qa@example.invalid')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                p.normalize_destination(channel,value)

    def test_masks_omit_complete_contacts(self):
        self.assertEqual(p.mask_destination('WhatsApp','+923001234567'), '+********4567')
        self.assertEqual(p.mask_destination('Email','fictional@example.invalid'), 'f***@example.invalid')
        self.assertEqual(p.mask_destination('Internal ToDo','internal-user'), 'i***')

    def test_quiet_hours_local_midnight_and_inclusive_exclusive_boundaries(self):
        # 18:30 UTC is 23:30 in Karachi; overnight quiet interval.
        self.assertTrue(p.quiet_now(self.now,'Asia/Karachi','22:00','08:00'))
        self.assertTrue(p.quiet_now(self.now.replace(hour=17,minute=0),'Asia/Karachi','22:00','08:00'))
        self.assertFalse(p.quiet_now(self.now.replace(hour=3,minute=0),'Asia/Karachi','22:00','08:00'))
        self.assertTrue(p.quiet_now(self.now,'UTC','18:30','19:00'))
        self.assertFalse(p.quiet_now(self.now,'UTC','17:00','18:30'))
        self.assertFalse(p.quiet_now(self.now,'UTC',None,None))
        self.assertTrue(p.quiet_now(self.now,'UTC','00:00','00:00'))

    def test_quiet_hours_dst_and_invalid_inputs(self):
        for instant in (datetime(2026,11,1,5,30,tzinfo=timezone.utc),
                        datetime(2026,11,1,6,30,tzinfo=timezone.utc)):
            self.assertTrue(p.quiet_now(instant,'America/New_York','01:00','02:00'))
        for zone,start,end,instant in [('Missing/Zone','22:00','08:00',self.now),
                ('UTC','24:00','08:00',self.now), ('UTC',None,'08:00',self.now),
                ('UTC','22:00','08:00',self.now.replace(tzinfo=None))]:
            with self.subTest(zone=zone,start=start), self.assertRaises(ValueError):
                p.quiet_now(instant,zone,start,end)

    def suppress(self, **values):
        args=dict(channel='Email',consent=True,opted_out=False,instant=self.now,
            timezone_name='UTC',quiet_start=None,quiet_end=None,sent_today=0,
            daily_limit=2,last_contact=None,cooldown_minutes=60)
        args.update(values)
        return p.suppression_reason(**args)

    def test_consent_optout_quiet_and_frequency_are_enforced(self):
        self.assertIsNone(self.suppress())
        self.assertEqual(self.suppress(consent=False),'CONSENT_REQUIRED')
        self.assertEqual(self.suppress(consent='1'),'CONSENT_REQUIRED')
        self.assertEqual(self.suppress(consent=False,opted_out=True),'OPTED_OUT')
        self.assertEqual(self.suppress(quiet_start='18:00',quiet_end='19:00'),'QUIET_HOURS')
        self.assertEqual(self.suppress(sent_today=2),'DAILY_LIMIT')
        self.assertEqual(self.suppress(last_contact=self.now-timedelta(minutes=59)),'COOLDOWN')
        self.assertEqual(self.suppress(last_contact=self.now+timedelta(minutes=1)),'COOLDOWN')
        self.assertIsNone(self.suppress(last_contact=self.now-timedelta(minutes=60)))

    def test_internal_does_not_require_customer_consent_but_remains_rate_limited(self):
        self.assertIsNone(self.suppress(channel='Internal ToDo',consent=False,opted_out=True))
        self.assertEqual(self.suppress(channel='Internal ToDo',sent_today=2),'DAILY_LIMIT')
        for values in ({'daily_limit':0}, {'daily_limit':True}, {'sent_today':-1},
                {'cooldown_minutes':1.5}, {'instant':self.now.replace(tzinfo=None)}):
            with self.subTest(values=values),self.assertRaises(ValueError):
                self.suppress(**values)

    def test_delivery_states_do_not_claim_manual_sent_or_regress_delivered(self):
        for before,after in [('Draft','Initiated'),('Draft','Queued'),('Queued','Sending'),
                ('Sending','Unknown'),('Unknown','Delivered'),('Sent','Failed'),
                ('Failed','Queued'),('Delivered','Acknowledged')]:
            self.assertTrue(p.transition_allowed(before,after))
        for before,after in [('Initiated','Sent'),('Draft','Delivered'),('Delivered','Sent'),
                ('Acknowledged','Failed'),('Cancelled','Queued'),('missing','Sent')]:
            self.assertFalse(p.transition_allowed(before,after))

    def test_event_identity_stable_and_scope_separated(self):
        args=['QA Company','QA Account','Due Promise','QA Promise','2026-12-04','Email','v1']
        first=p.event_key(*args)
        self.assertEqual(first,p.event_key(*args))
        self.assertEqual(len(first),64)
        for index in (0,1,3,4,6):
            changed=args.copy();changed[index]+='2'
            self.assertNotEqual(first,p.event_key(*changed))
        for index in (2,5):
            changed=args.copy();changed[index]='Unknown'
            with self.assertRaises(ValueError):p.event_key(*changed)

    def signature(self, body=b'{"status":"delivered"}',timestamp=None,nonce='synthetic_nonce_1234'):
        timestamp=timestamp or str(int(self.now.timestamp()))
        secret='synthetic-test-secret-'+'x'*32
        signature=hmac.new(secret.encode(),timestamp.encode()+b'.'+nonce.encode()+b'.'+body,hashlib.sha256).hexdigest()
        return dict(secret=secret,body=body,timestamp=timestamp,nonce=nonce,signature=signature,instant=self.now)

    def test_webhook_authenticates_exact_bytes_timestamp_and_nonce(self):
        args=self.signature()
        replay=p.verify_webhook(**args)
        self.assertEqual(len(replay),64)
        self.assertEqual(replay,p.verify_webhook(**args))
        for changes in ({'body':b'{"status":"failed"}'},{'nonce':'different_nonce_1234'},
                {'timestamp':str(int(self.now.timestamp())+1)}, {'signature':'0'*64},
                {'secret':'wrong-secret-'+'y'*32}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                p.verify_webhook(**{**args,**changes})

    def test_webhook_replay_key_survives_provider_timestamp_change(self):
        first=p.verify_webhook(**self.signature())
        second=p.verify_webhook(**self.signature(timestamp=str(int(self.now.timestamp())+1)))
        self.assertEqual(first,second)

    def test_webhook_rejects_expiry_future_skew_and_unbounded_input(self):
        args=self.signature()
        for changes in ({'instant':self.now+timedelta(seconds=301)},
                {'instant':self.now-timedelta(seconds=301)}, {'body':b'x'*65537},
                {'secret':'short'},{'nonce':'short'},{'signature':'bad'},
                {'max_age':0},{'instant':self.now.replace(tzinfo=None)}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                p.verify_webhook(**{**args,**changes})


if __name__=='__main__':
    unittest.main()
