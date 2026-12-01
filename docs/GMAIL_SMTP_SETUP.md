# Gmail SMTP Setup Guide (Google App Passwords)

MarketingFlow AI uses **Gmail SMTP** (`smtp.gmail.com`, Port `587`, `STARTTLS`) with **Google App Passwords** as the primary, zero-Google-Cloud-setup way to send real emails from your approved sender account:

- `harirk15112003@gmail.com`

---

## 1. Prerequisites on Your Google Account

1. Sign into `harirk15112003@gmail.com`.
2. Ensure **2-Step Verification** is **ON** under [Google Account Security](https://myaccount.google.com/security).
3. Go to **Security → 2-Step Verification → App passwords** (or visit `https://myaccount.google.com/apppasswords`).
4. Create a new App Password (e.g., named `MarketingFlow AI`) and copy the **16-character password** shown by Google.

---

## 2. Configure Sender Account in MarketingFlow AI

1. Open **Settings → Email Configuration → SMTP Sender Accounts (Gmail App Passwords)**.
2. For `harirk15112003@gmail.com`:
   - **SMTP Username:** `harirk15112003@gmail.com` *(must match the selected sender)*
   - **16-Character Google App Password:** paste the 16-character password
   - Click **Save App Password**, then **Test SMTP Connection** (`smtp.gmail.com:587 STARTTLS`).
   - Optionally enter a test address and click **Send Test Email**.

> **Security Notes:**
> - App Passwords are encrypted at rest on the backend (`storage/.mf_gmail_smtp_secrets.enc`) using Fernet and your local master key (`storage/.mf_master.key`).
> - Passwords are never returned in API responses, logs, browser `localStorage`, or Git.

---

## 3. Alternative Option If App Passwords Are Not Supported

Some Google Workspace organizations or accounts without 2-Step Verification disable App Passwords.
If an account cannot generate an App Password, MarketingFlow AI retains an **Alternative: Google OAuth 2.0** connection option inside each sender card (see [GMAIL_OAUTH_SETUP.md](GMAIL_OAUTH_SETUP.md)).
