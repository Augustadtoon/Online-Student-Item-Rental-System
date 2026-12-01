# Email and SMS notifications

The app always saves in-app notifications. Email and SMS are optional and are
sent only when their provider is configured. Provider settings are read from
environment variables; do not put credentials in source code or commit them.

## SMTP email

For Gmail, the simplest setup is to use a Gmail address and a Google
**App Password** (not the normal Gmail password):

| Variable | Required | Description |
| --- | --- | --- |
| `SCHOOL_BORROWING_GMAIL_ADDRESS` | Yes | Gmail address used as the sender |
| `SCHOOL_BORROWING_GMAIL_APP_PASSWORD` | Yes | 16-character Google App Password |

The Gmail shortcut uses `smtp.gmail.com` with STARTTLS on port 587. Enable
2-Step Verification on the Google account before creating the App Password.
These values must be configured in the deployment environment and must not be
committed to the repository.

For local Streamlit use, copy `.streamlit/secrets.toml.example` to
`.streamlit/secrets.toml`, replace the placeholders, and restart Streamlit.

For other SMTP providers, use the settings below:

Set these variables in the environment used to launch Streamlit:

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `SCHOOL_BORROWING_SMTP_HOST` | Yes | — | SMTP server hostname |
| `SCHOOL_BORROWING_SMTP_PORT` | No | `587` | SMTP server port |
| `SCHOOL_BORROWING_SMTP_FROM` | Yes | — | Verified sender address |
| `SCHOOL_BORROWING_SMTP_USERNAME` | No | — | SMTP login username |
| `SCHOOL_BORROWING_SMTP_PASSWORD` | No | — | SMTP login password |
| `SCHOOL_BORROWING_SMTP_USE_TLS` | No | `true` (`false` when SSL is enabled) | Use STARTTLS |
| `SCHOOL_BORROWING_SMTP_USE_SSL` | No | `false` | Use implicit TLS (typically port 465) |

Use only one of STARTTLS or implicit TLS. For implicit TLS, set
`SCHOOL_BORROWING_SMTP_USE_SSL=true`; STARTTLS then defaults to disabled. If
SMTP authentication is enabled, TLS is required. The app does not send email
over an unencrypted SMTP connection.

## Twilio SMS

Set all three variables to enable SMS:

| Variable | Description |
| --- | --- |
| `SCHOOL_BORROWING_TWILIO_ACCOUNT_SID` | Twilio Account SID |
| `SCHOOL_BORROWING_TWILIO_AUTH_TOKEN` | Twilio Auth Token |
| `SCHOOL_BORROWING_TWILIO_FROM_NUMBER` | Twilio SMS-enabled sender number in E.164 format |

User phone numbers must also use E.164 format (for example, `+15551234567`).
Twilio account permissions, destination-country rules, and messaging charges
still apply.

Password-reset codes are sent by Gmail first, or by Twilio SMS when the
registered phone number is entered and Gmail is unavailable. If neither
provider is configured, the app stops and does not display a demo code.

## Recipient addresses

Users may enter an email and international phone number during registration,
or update them under **Account → Change Password → Notification Contacts**.
Missing or invalid destinations are skipped and logged. Provider errors are
logged; the saved in-app notification is retained.

Configure these values through your operating system or deployment secret
manager before starting the app. Do not paste credentials into chat, source
files, or `.env` files that are committed to the repository.

Run `python init_db.py` after updating the app so existing databases gain
missing fields, including rental rates and saved rental-rate snapshots, before
the app starts.
