# Google Cloud OAuth 2.0 & Gmail API Setup Guide

This guide explains how to authorize the approved Gmail sender account in MarketingFlow AI using real Google OAuth 2.0 and the Gmail API (no Gmail passwords, no simulation):

- `harirk15112003@gmail.com`

---

## 1. Create / Select a Google Cloud Project & Enable Gmail API

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (e.g., `MarketingFlow AI`) or select an existing project.
3. Go to **APIs & Services → Library**, search for **Gmail API**, and click **Enable**.

---

## 2. Configure the OAuth Consent Screen

1. Go to **APIs & Services → OAuth consent screen** (or **Google Auth Platform → Branding / Audience**).
2. Choose **External** (or **Internal** if using Google Workspace for your domain).
3. Fill in:
   - **App name:** `MarketingFlow AI`
   - **User support email:** `harirk15112003@gmail.com`
   - **Developer contact information:** your admin email
4. Under **Scopes**, add:
   - `https://www.googleapis.com/auth/gmail.send` *(required to send emails via Gmail API)*
   - `https://www.googleapis.com/auth/userinfo.email` *(required to verify authenticated sender email matches the selected account)*
   - `openid`
   > Only request the minimum required Gmail scopes. Avoid broad `https://mail.google.com/` full-mailbox scope unless explicitly required later.
5. Under **Test users** (while Publishing Status is **Testing**):
   - Add `harirk15112003@gmail.com`
   - **Publishing note:** While the app is in **Testing** mode, Google limits OAuth refresh tokens for unverified apps (testing refresh tokens can expire after 7 days) and restricts logins to listed test users. For long-lived production sending, submit the app for Google OAuth Verification once your privacy policy and domain verification are ready.

---

## 3. Create OAuth 2.0 Web Application Credentials

1. Go to **APIs & Services → Credentials → + CREATE CREDENTIALS → OAuth client ID**.
2. Application type: **Web application**.
3. Name: `MarketingFlow AI Local & Production Web`.
4. **Authorized redirect URIs** — add:
   - Local development: `http://127.0.0.1:8000/api/communication/gmail/callback`
   - Also add `http://localhost:8000/api/communication/gmail/callback` if you access the backend via `localhost`.
5. Click **Create** and copy your **Client ID** and **Client Secret**.

---

## 4. Configure Backend Environment Variables

Copy `.env.example` to `.env` in `c:\marketing\backend\.env` (or `c:\marketing\.env`) and set:

```env
FRONTEND_BASE_URL=http://127.0.0.1:5173
PUBLIC_BASE_URL=http://127.0.0.1:8000
GOOGLE_OAUTH_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=your-client-secret
GOOGLE_OAUTH_REDIRECT_URI=http://127.0.0.1:8000/api/communication/gmail/callback
```

Restart the FastAPI backend after saving `.env`.

> **Security Notes:**
> - Never commit `.env` or OAuth secrets to git.
> - OAuth access tokens and refresh tokens are encrypted at rest with Fernet (`storage/.mf_gmail_tokens.enc`) using your local backend master key (`storage/.mf_master.key`) and are never exposed to frontend code or `localStorage`.

---

## 5. Connect & Verify Your Gmail Account

1. Start MarketingFlow AI and open **Settings → Email Configuration → SMTP Sender Accounts (Gmail App Passwords)** and expand **Alternative: Google OAuth 2.0**.
2. Click **Connect via OAuth** on `harirk15112003@gmail.com`, sign into **that exact Google account**, and grant permission.
3. Return to Settings and send a **Test Email**.
4. MarketingFlow AI strictly rejects authorization if the authenticated Google account email does not match `harirk15112003@gmail.com`.
