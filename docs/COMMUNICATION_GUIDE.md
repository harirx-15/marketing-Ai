# Personalized Customer Communication Automation — Provider & Compliance Guide

## Overview
The Personalized Communication module integrates directly with MarketingFlow AI's **Workspaces**, **Universal Data Lab**, **AI Analyst**, and **Automation Studio** via `/api/communication/*` and the **Personalized Communication** sidebar hub.

## Supported Providers & Required `.env` Variables

### 1. Email Delivery
Set `EMAIL_PROVIDER` in `.env` (`simulation`, `smtp`, `resend`, `sendgrid`, or `ses`):
- **Simulation Mode (`EMAIL_PROVIDER=simulation`)**: Default when unconfigured; generates full drafts and preview logs marked `simulated` without sending external mail.
- **SMTP (`EMAIL_PROVIDER=smtp`)**: Set `SMTP_HOST`, `SMTP_PORT` (e.g. `587`), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_USE_TLS=true`, `EMAIL_SENDER_NAME`, `EMAIL_SENDER_ADDRESS`.
- **Resend (`EMAIL_PROVIDER=resend`)**: Set `RESEND_API_KEY` (or `EMAIL_API_KEY`) and verified `EMAIL_SENDER_ADDRESS`.
- **SendGrid (`EMAIL_PROVIDER=sendgrid`)**: Set `SENDGRID_API_KEY` (or `EMAIL_API_KEY`) and verified `EMAIL_SENDER_ADDRESS`.
- **Amazon SES (`EMAIL_PROVIDER=ses`)**: Set `AWS_SES_REGION`, standard AWS credentials in backend environment, and `EMAIL_SENDER_ADDRESS` (requires `boto3`).

### 2. SMS Automation
Set `SMS_PROVIDER` in `.env` (`simulation`, `twilio`, or `india_dlt_sms`):
- **Twilio (`SMS_PROVIDER=twilio`)**: Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`.
- **India TRAI/DLT Gateway (`SMS_PROVIDER=india_dlt_sms`)**: Set `SMS_API_KEY`, `SMS_API_URL`, `SMS_SENDER_ID` (DLT Header ID), `SMS_DLT_ENTITY_ID`, and enter the approved `dlt_template_id` on promotional campaigns.

### 3. Official WhatsApp Business Platform
Set `WHATSAPP_PROVIDER=whatsapp_cloud` along with `WHATSAPP_ACCESS_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID`. Only official Meta Cloud API template messages for opted-in contacts are supported.

## Compliance & Safeguards
- **Never Inferred Consent**: Supplying an email or mobile number never implies marketing opt-in.
- **Suppression & One-Click Unsubscribe**: Promotional emails include a tokenized `/api/communication/unsubscribe/{token}` link and `List-Unsubscribe` header that automatically updates `ConsentRecord` and `SuppressionEntry`.
- **Idempotency & Frequency Caps**: Each `(campaign_id, contact_id, recipient)` uses a unique `idempotency_key` to prevent duplicate sends across retries, plus configurable workspace frequency caps.
