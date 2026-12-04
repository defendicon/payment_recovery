"""Pure communication policy. No database access or external side effects.

Templates produce plain text. HTML views must escape the returned text and
provider adapters must preserve its plain-text semantics.
"""
from datetime import datetime
from hashlib import sha256
import hmac
import json
import re
from string import Formatter
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

PLACEHOLDERS = frozenset({
    'customer_name', 'company', 'currency', 'outstanding', 'agreed_payment',
    'due_date', 'promise_status', 'officer_name', 'next_followup_date',
})
EVENTS = (
    'Manual', 'Upcoming Promise', 'Due Promise', 'Broken Promise',
    'Overdue Follow-up', 'Installment Due', 'Installment Missed',
    'Risk Threshold', 'Inactivity', 'High Priority', 'Escalation Reminder',
)
CHANNELS = ('WhatsApp', 'SMS', 'Email', 'Internal ToDo')
LANGUAGES = ('English', 'Urdu', 'Roman Urdu')
STATES = {
    'Draft': frozenset({'Initiated', 'Queued', 'Cancelled'}),
    'Initiated': frozenset({'Acknowledged', 'Cancelled'}),
    'Queued': frozenset({'Sending', 'Cancelled', 'Suppressed'}),
    'Sending': frozenset({'Sent', 'Failed', 'Unknown'}),
    'Unknown': frozenset({'Sent', 'Delivered', 'Failed', 'Acknowledged'}),
    'Failed': frozenset({'Queued', 'Delivered', 'Acknowledged'}),
    'Sent': frozenset({'Delivered', 'Failed', 'Acknowledged'}),
    'Delivered': frozenset({'Acknowledged'}),
    'Acknowledged': frozenset(), 'Cancelled': frozenset(),
    'Suppressed': frozenset(),
}


def validate_template(template):
    if not isinstance(template, str) or not template.strip() or len(template) > 4000:
        raise ValueError('Enter a message template of up to 4000 characters.')
    for _, field, spec, conversion in Formatter().parse(template):
        if field is not None and (field not in PLACEHOLDERS or spec or conversion):
            raise ValueError('Only approved plain placeholders are allowed.')
    return template


def render_template(template, context):
    validate_template(template)
    if not isinstance(context, dict) or set(context) - PLACEHOLDERS:
        raise ValueError('Invalid message context.')
    values = {}
    for _, field, _, _ in Formatter().parse(template):
        if field is None:
            continue
        value = context.get(field)
        if value is None or isinstance(value, (dict, list, tuple, set)):
            raise ValueError('Missing or invalid message placeholder: ' + field)
        value = str(value)
        if len(value) > 500 or '\x00' in value:
            raise ValueError('Message placeholder is too long or invalid.')
        values[field] = value
    message = template.format_map(values)
    if len(message) > 8000:
        raise ValueError('Rendered message is too long.')
    return message


def normalize_destination(channel, destination):
    if not isinstance(destination, str) or len(destination) > 254:
        raise ValueError('Invalid approved contact.')
    value = destination.strip()
    if channel in ('WhatsApp', 'SMS'):
        # International E.164 only; no guessing a country code.
        if not re.fullmatch(r'\+[1-9][0-9]{7,14}', value):
            raise ValueError('Use an approved international phone number.')
    elif channel == 'Email':
        if not re.fullmatch(r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?\.[a-zA-Z]{2,63}", value):
            raise ValueError('Use a single approved email address.')
        local, domain = value.rsplit('@', 1)
        if (local.startswith('.') or local.endswith('.') or '..' in local
                or len(local) > 64 or any(not re.fullmatch(
                    r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', label
                ) for label in domain.split('.'))):
            raise ValueError('Use a single approved email address.')
        value = local + '@' + domain.lower()
    elif channel == 'Internal ToDo':
        if not value or any(c in value for c in '\r\n\x00'):
            raise ValueError('Invalid internal recipient.')
    else:
        raise ValueError('Unsupported communication channel.')
    return value


def mask_destination(channel, destination):
    value = normalize_destination(channel, destination)
    if channel in ('WhatsApp', 'SMS'):
        return '+' + '*' * (len(value) - 5) + value[-4:]
    if '@' in value:
        local, domain = value.rsplit('@', 1)
        return local[:1] + '***@' + domain
    return value[:1] + '***'


def _minute(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value):
        raise ValueError('Quiet hours must use HH:MM.')
    hour, minute = map(int, value.split(':'))
    return hour * 60 + minute


def quiet_now(instant, timezone_name, start, end):
    if not isinstance(instant, datetime) or instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError('An aware delivery timestamp is required.')
    try:
        local = instant.astimezone(ZoneInfo(timezone_name))
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        raise ValueError('Invalid communication timezone.') from None
    if start is None and end is None:
        return False
    first, last = _minute(start), _minute(end)
    minute = local.hour * 60 + local.minute
    if first == last:
        return True  # Fail closed: an equal interval means all-day quiet.
    if first < last:
        return first <= minute < last
    return minute >= first or minute < last


def suppression_reason(*, channel, consent, opted_out, instant, timezone_name,
                       quiet_start, quiet_end, sent_today, daily_limit,
                       last_contact=None, cooldown_minutes=0):
    if channel not in CHANNELS:
        raise ValueError('Unsupported communication channel.')
    if not isinstance(instant, datetime) or instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError('An aware delivery timestamp is required.')
    for value, minimum, maximum in ((sent_today, 0, 1000000), (daily_limit, 1, 100),
                                    (cooldown_minutes, 0, 525600)):
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError('Invalid communication frequency setting.')
    if channel != 'Internal ToDo':
        if opted_out:
            return 'OPTED_OUT'
        if consent is not True:
            return 'CONSENT_REQUIRED'
        if quiet_now(instant, timezone_name, quiet_start, quiet_end):
            return 'QUIET_HOURS'
    if sent_today >= daily_limit:
        return 'DAILY_LIMIT'
    if last_contact is not None:
        if not isinstance(last_contact, datetime) or last_contact.tzinfo is None or last_contact.utcoffset() is None:
            raise ValueError('An aware last-contact timestamp is required.')
        # A future contact timestamp also suppresses sending until reconciled.
        if (instant - last_contact).total_seconds() < cooldown_minutes * 60:
            return 'COOLDOWN'
    return None


def transition_allowed(previous, following):
    return previous in STATES and following in STATES[previous]


def event_key(company, account, event, reference, slot, channel, template_version):
    values = (company, account, event, reference, slot, channel, template_version)
    if any(not isinstance(v, str) or not v.strip() or len(v) > 200 for v in values):
        raise ValueError('Invalid event identity.')
    if event not in EVENTS or channel not in CHANNELS:
        raise ValueError('Invalid event or channel.')
    return sha256(json.dumps(values, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def verify_webhook(secret, body, timestamp, nonce, signature, instant, max_age=300):
    """Authenticate raw bytes; caller must atomically persist returned replay key.

    No payload may be trusted before this check. Timestamp and nonce are signed
    along with the exact body. Never log the secret, signature or raw body.
    """
    if not isinstance(secret, str) or len(secret) < 32:
        raise ValueError('Webhook authentication is not configured.')
    if type(max_age) is not int or not 1 <= max_age <= 900:
        raise ValueError('Invalid webhook age limit.')
    if not isinstance(body, bytes) or len(body) > 65536:
        raise ValueError('Invalid webhook body.')
    if not isinstance(timestamp, str) or not re.fullmatch(r'[0-9]{10}', timestamp):
        raise ValueError('Invalid webhook timestamp.')
    if not isinstance(nonce, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', nonce):
        raise ValueError('Invalid webhook nonce.')
    if not isinstance(signature, str) or not re.fullmatch(r'[0-9a-f]{64}', signature):
        raise ValueError('Invalid webhook signature.')
    if not isinstance(instant, datetime) or instant.tzinfo is None:
        raise ValueError('An aware verification timestamp is required.')
    if abs(instant.timestamp() - int(timestamp)) > max_age:
        raise ValueError('Expired webhook timestamp.')
    content = timestamp.encode() + b'.' + nonce.encode() + b'.' + body
    expected = hmac.new(secret.encode(), content, 'sha256').hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise ValueError('Invalid webhook signature.')
    return sha256(nonce.encode()).hexdigest()
