from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

from app.core.config import get_settings


SAMPLE_CATALOG = [
    {
        "key": "digital_ads",
        "filename": "demo_digital_advertising.csv",
        "format": "csv",
        "title": "Demo: Digital Advertising Performance (60 Days)",
        "category": "digital_advertising",
        "description": "Synthetic Google Ads, Meta Ads, and LinkedIn Ads daily performance with spend, impressions, clicks, conversions, and revenue.",
    },
    {
        "key": "crm_leads",
        "filename": "demo_crm_leads.csv",
        "format": "csv",
        "title": "Demo: B2B CRM & Lead Pipeline",
        "category": "crm_leads",
        "description": "Synthetic lead pipeline with budgets, lead sources, statuses, follow-up dates, overdue records, and conversion labels.",
    },
    {
        "key": "ecommerce_sales",
        "filename": "demo_ecommerce_sales.xlsx",
        "format": "xlsx",
        "title": "Demo: E-commerce Orders & Customer Revenue",
        "category": "ecommerce_sales",
        "description": "Synthetic order transactions with repeat customer IDs, product categories, AOV, and revenue over 60 days.",
    },
    {
        "key": "social_media",
        "filename": "demo_social_media.csv",
        "format": "csv",
        "title": "Demo: Social Media Content Performance",
        "category": "social_media",
        "description": "Synthetic Instagram, LinkedIn, and YouTube post metrics including reach, likes, comments, shares, saves, and video views.",
    },
    {
        "key": "email_marketing",
        "filename": "demo_email_campaigns.csv",
        "format": "csv",
        "title": "Demo: Email Marketing Campaigns",
        "category": "email_marketing",
        "description": "Synthetic newsletter and lifecycle email metrics including delivered, opens, clicks, bounces, unsubscribes, and conversions.",
    },
    {
        "key": "website_analytics",
        "filename": "demo_website_analytics.json",
        "format": "json",
        "title": "Demo: Website Traffic & Funnel Analytics",
        "category": "website_analytics",
        "description": "Synthetic website sessions, users, page views, landing pages, bounce rate, and goal conversions in JSON format.",
    },
    {
        "key": "marketing_expenditure",
        "filename": "demo_marketing_expenditure.csv",
        "format": "csv",
        "title": "Demo: Multi-Channel Marketing Budget & ROI",
        "category": "marketing_budget_roi",
        "description": "Synthetic monthly/weekly channel expenditure, leads, conversions, and revenue across 5 channels.",
    },
    {
        "key": "customer_comm",
        "filename": "demo_customer_communications.csv",
        "format": "csv",
        "title": "Demo: Customer Communication & Consent List",
        "category": "crm_leads",
        "description": "Synthetic customer contacts with email/SMS/WhatsApp consent flags, company names, product interests, previous interactions, and edge cases (invalid email, duplicate, unsubscribed).",
    },
]


def ensure_sample_files() -> dict[str, Path]:
    settings = get_settings()
    out_dir = settings.sample_data_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    start_day = date.today() - timedelta(days=60)
    paths: dict[str, Path] = {}

    # 1. Digital Advertising (60 days x 4 campaigns = 240 rows)
    p1 = out_dir / "demo_digital_advertising.csv"
    if not p1.exists():
        campaigns = [
            ("Search_Brand_Exact", "Google Ads", 1800, 3.8),
            ("Meta_Retargeting_Catalog", "Meta Ads", 2400, 3.2),
            ("Meta_Prospecting_Broad", "Meta Ads", 3200, 0.95),  # Deliberate underperformer
            ("LinkedIn_ABM_DecisionMakers", "LinkedIn Ads", 2800, 2.3),
        ]
        rows = []
        for day_idx in range(60):
            d = (start_day + timedelta(days=day_idx)).isoformat()
            trend_mult = 1.0 + 0.004 * day_idx + 0.12 * np.sin(day_idx / 7.0 * 2 * np.pi)
            for cname, ch, base_spend, target_roas in campaigns:
                spend = round(float(base_spend * trend_mult * rng.uniform(0.85, 1.18)), 2)
                impr = int(spend * rng.uniform(14, 24))
                ctr = rng.uniform(0.015, 0.038) if ch != "Meta_Prospecting_Broad" else rng.uniform(0.008, 0.014)
                clicks = max(1, int(impr * ctr))
                conv_rate = 0.065 if target_roas > 2 else 0.018
                conversions = max(0, int(clicks * conv_rate * rng.uniform(0.7, 1.3)))
                revenue = round(float(spend * target_roas * rng.uniform(0.82, 1.2)), 2)
                rows.append(
                    {
                        "date": d,
                        "campaign_name": cname,
                        "channel": ch,
                        "impressions": impr,
                        "clicks": clicks,
                        "advertising_cost": spend,
                        "conversions": conversions,
                        "revenue": revenue,
                    }
                )
        # Inject one deliberate missing value & whitespace to showcase Data Lab quality report
        rows[3]["clicks"] = None
        rows[10]["channel"] = " Meta Ads "
        pd.DataFrame(rows).to_csv(p1, index=False)
    paths["digital_ads"] = p1

    # 2. CRM Leads (80 synthetic leads)
    p2 = out_dir / "demo_crm_leads.csv"
    if not p2.exists():
        sources = ["Organic Search", "Referral", "Google Ads", "LinkedIn Ads", "Meta Ads", "Webinar"]
        statuses = ["Qualified", "Proposal Sent", "Demo Scheduled", "Contacted", "New", "Lost"]
        industries = ["SaaS", "E-commerce", "Healthcare", "Education", "Manufacturing", "Hospitality"]
        cities = ["Mumbai", "Bengaluru", "Delhi", "Pune", "Hyderabad"]
        interests = ["Performance Marketing", "CRM Automation", "SEO & Content", "Analytics Retainer"]
        rows = []
        for i in range(1, 81):
            src = str(rng.choice(sources, p=[0.2, 0.15, 0.25, 0.15, 0.15, 0.1]))
            st = str(rng.choice(statuses, p=[0.22, 0.16, 0.16, 0.22, 0.14, 0.1]))
            budget = int(rng.choice([25000, 45000, 75000, 120000, 200000, 350000]))
            fup_offset = int(rng.integers(-22, 10))
            fup_date = (date.today() + timedelta(days=fup_offset)).isoformat() if i % 9 != 0 else ""
            crm_score = int(np.clip(40 + (budget / 8000) + (20 if st in ("Qualified", "Proposal Sent", "Demo Scheduled") else 0) + rng.integers(-15, 15), 10, 98))
            converted = "Yes" if (st in ("Qualified", "Proposal Sent") and crm_score >= 68 and rng.random() > 0.35) else "No"
            rows.append(
                {
                    "lead_id": f"DEMO-L{1000 + i}",
                    "lead_name": f"Sample Prospect {i}",
                    "email": f"prospect{i}@example-demo.invalid",
                    "phone": f"+91-90000-{10000 + i}",
                    "lead_source": src,
                    "lead_status": st,
                    "industry": str(rng.choice(industries)),
                    "location": str(rng.choice(cities)),
                    "budget": budget,
                    "interest": str(rng.choice(interests)),
                    "lead_score": crm_score,
                    "follow_up_date": fup_date,
                    "conversion_status": converted,
                }
            )
        pd.DataFrame(rows).to_csv(p2, index=False)
    paths["crm_leads"] = p2

    # 3. E-commerce Sales (XLSX)
    p3 = out_dir / "demo_ecommerce_sales.xlsx"
    if not p3.exists():
        cats = ["Skincare", "Supplements", "Apparel", "Accessories"]
        prods = {"Skincare": "Glow Serum", "Supplements": "Daily Greens", "Apparel": "Linen Tee", "Accessories": "Travel Tote"}
        rows = []
        for idx in range(160):
            d = (start_day + timedelta(days=int(idx * 60 / 160))).isoformat()
            cat = str(rng.choice(cats))
            cust_num = int(rng.integers(1, 55))  # Repeat buyers across 54 customers
            orders = 1
            aov = round(float(rng.uniform(1200, 5800)), 2)
            rows.append(
                {
                    "order_date": d,
                    "customer_id": f"CUST-{cust_num:03d}",
                    "product_category": cat,
                    "product_name": prods[cat],
                    "orders": orders,
                    "revenue": aov,
                    "channel": str(rng.choice(["Organic", "Meta Ads", "Google Shopping", "Email"])),
                }
            )
        pd.DataFrame(rows).to_excel(p3, index=False)
    paths["ecommerce_sales"] = p3

    # 4. Social Media
    p4 = out_dir / "demo_social_media.csv"
    if not p4.exists():
        rows = []
        for i in range(45):
            d = (start_day + timedelta(days=int(i * 60 / 45))).isoformat()
            plat = str(rng.choice(["Instagram", "LinkedIn", "YouTube Shorts"]))
            reach = int(rng.integers(2500, 28000))
            impr = int(reach * rng.uniform(1.15, 1.6))
            likes = int(reach * rng.uniform(0.03, 0.09))
            comments = int(likes * rng.uniform(0.05, 0.15))
            shares = int(likes * rng.uniform(0.08, 0.25))
            saves = int(likes * rng.uniform(0.1, 0.3))
            rows.append(
                {
                    "posting_date": d,
                    "platform": plat,
                    "post_name": f"{plat} Campaign Post #{i + 1}",
                    "reach": reach,
                    "impressions": impr,
                    "likes": likes,
                    "comments": comments,
                    "shares": shares,
                    "saves": saves,
                    "video_views": int(reach * 0.7) if plat != "LinkedIn" else 0,
                }
            )
        pd.DataFrame(rows).to_csv(p4, index=False)
    paths["social_media"] = p4

    # 5. Email Marketing
    p5 = out_dir / "demo_email_campaigns.csv"
    if not p5.exists():
        rows = []
        for i in range(24):
            d = (start_day + timedelta(days=i * 2)).isoformat()
            sent = int(rng.integers(4000, 12000))
            bounces = int(sent * rng.uniform(0.008, 0.025))
            delivered = sent - bounces
            opens = int(delivered * rng.uniform(0.22, 0.42))
            clicks = int(opens * rng.uniform(0.10, 0.24))
            conv = int(clicks * rng.uniform(0.05, 0.14))
            rows.append(
                {
                    "sent_date": d,
                    "email_campaign": f"Lifecycle Drop #{i + 1}",
                    "emails_sent": sent,
                    "delivered": delivered,
                    "opens": opens,
                    "clicks": clicks,
                    "bounces": bounces,
                    "unsubscribes": int(delivered * rng.uniform(0.001, 0.005)),
                    "conversions": conv,
                    "revenue": round(conv * float(rng.uniform(2200, 4800)), 2),
                }
            )
        pd.DataFrame(rows).to_csv(p5, index=False)
    paths["email_marketing"] = p5

    # 6. Website Analytics (JSON)
    p6 = out_dir / "demo_website_analytics.json"
    if not p6.exists():
        rows = []
        pages = ["/pricing", "/solutions/agency", "/blog/roi-guide", "/demo-request"]
        sources = ["Organic Search", "Direct", "Paid Search", "Referral"]
        for i in range(60):
            d = (start_day + timedelta(days=i)).isoformat()
            sessions = int(850 + i * 7 + rng.integers(-90, 140))
            users = int(sessions * rng.uniform(0.76, 0.88))
            pv = int(sessions * rng.uniform(2.1, 3.4))
            conv = int(sessions * rng.uniform(0.025, 0.055))
            rows.append(
                {
                    "date": d,
                    "traffic_source": str(rng.choice(sources)),
                    "landing_page": str(rng.choice(pages)),
                    "sessions": sessions,
                    "users": users,
                    "page_views": pv,
                    "bounce_rate": round(float(rng.uniform(34, 58)), 1),
                    "conversions": conv,
                }
            )
        p6.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    paths["website_analytics"] = p6

    # 7. Marketing Expenditure & ROI
    p7 = out_dir / "demo_marketing_expenditure.csv"
    if not p7.exists():
        rows = []
        channels = ["Google Search", "Meta Social", "Content & SEO", "Email CRM", "Events & Partnerships"]
        for w in range(16):
            d = (start_day + timedelta(days=w * 4)).isoformat()
            for ch in channels:
                cost = round(float(rng.uniform(12000, 48000)), 2)
                leads = int(cost / rng.uniform(180, 450))
                conv = max(1, int(leads * rng.uniform(0.06, 0.16)))
                rev = round(float(conv * rng.uniform(11000, 26000)), 2)
                rows.append(
                    {
                        "date": d,
                        "marketing_channel": ch,
                        "marketing_expenditure": cost,
                        "leads": leads,
                        "conversions": conv,
                        "revenue": rev,
                    }
                )
        pd.DataFrame(rows).to_csv(p7, index=False)
    paths["marketing_expenditure"] = p7

    # 8. Customer Communication & Consent List (synthetic test dataset with consent & edge cases)
    p8 = out_dir / "demo_customer_communications.csv"
    if not p8.exists():
        comm_rows = [
            {"customer_name": "Rahul Sharma", "email_id": "rahul.sharma@example-demo.invalid", "mobile_number": "9876543210", "company": "ABC Technologies", "city": "Chennai", "product_interest": "Industrial packaging machinery", "customer_status": "Interested", "previous_interactions": "Requested a quotation", "last_purchase_date": "", "follow_up_date": (date.today() - timedelta(days=2)).isoformat(), "email_consent": "Yes", "sms_consent": "Yes", "whatsapp_opt_in": "Yes", "unsubscribe_status": "No", "customer_category": "Manufacturing", "lead_score": 86},
            {"customer_name": "Priya Nair", "email_id": "priya.nair@example-demo.invalid", "mobile_number": "+919811122334", "company": "Southern Foods Pvt Ltd", "city": "Chennai", "product_interest": "Automated carton sealers", "customer_status": "Interested", "previous_interactions": "Requested a quotation", "last_purchase_date": (date.today() - timedelta(days=45)).isoformat(), "follow_up_date": (date.today() - timedelta(days=3)).isoformat(), "email_consent": "Yes", "sms_consent": "No", "whatsapp_opt_in": "Yes", "unsubscribe_status": "No", "customer_category": "FMCG", "lead_score": 82},
            {"customer_name": "Ananya Verma", "email_id": "ananya.verma@example-demo.invalid", "mobile_number": "9820011223", "company": "Verma Retail Group", "city": "Mumbai", "product_interest": "CRM Automation", "customer_status": "Qualified", "previous_interactions": "Attended product webinar", "last_purchase_date": (date.today() - timedelta(days=60)).isoformat(), "follow_up_date": date.today().isoformat(), "email_consent": "Yes", "sms_consent": "Yes", "whatsapp_opt_in": "No", "unsubscribe_status": "No", "customer_category": "Retail", "lead_score": 78},
            {"customer_name": "Vikram Patel", "email_id": "vikram.patel@example-demo.invalid", "mobile_number": "9725098765", "company": "Patel Logistics", "city": "Ahmedabad", "product_interest": "Warehouse labeling systems", "customer_status": "New", "previous_interactions": "", "last_purchase_date": "", "follow_up_date": "", "email_consent": "No", "sms_consent": "No", "whatsapp_opt_in": "No", "unsubscribe_status": "No", "customer_category": "Logistics", "lead_score": 55},
            {"customer_name": "Meera Krishnan", "email_id": "meera.k@example-demo.invalid", "mobile_number": "9840055667", "company": "Kaveri Textiles", "city": "Coimbatore", "product_interest": "Shrink wrap machines", "customer_status": "Converted", "previous_interactions": "Purchased annual plan", "last_purchase_date": (date.today() - timedelta(days=120)).isoformat(), "follow_up_date": "", "email_consent": "Yes", "sms_consent": "Yes", "whatsapp_opt_in": "Yes", "unsubscribe_status": "Yes", "customer_category": "Textiles", "lead_score": 90},
            {"customer_name": "Bad Email Contact", "email_id": "not-a-valid-email", "mobile_number": "12345", "company": "Invalid Corp", "city": "Delhi", "product_interest": "Analytics", "customer_status": "New", "previous_interactions": "", "last_purchase_date": "", "follow_up_date": "", "email_consent": "Yes", "sms_consent": "No", "whatsapp_opt_in": "No", "unsubscribe_status": "No", "customer_category": "Other", "lead_score": 40},
            {"customer_name": "Rahul Duplicate", "email_id": "rahul.sharma@example-demo.invalid", "mobile_number": "9876543210", "company": "ABC Technologies", "city": "Chennai", "product_interest": "Industrial packaging machinery", "customer_status": "Interested", "previous_interactions": "Requested a quotation", "last_purchase_date": "", "follow_up_date": "", "email_consent": "Yes", "sms_consent": "Yes", "whatsapp_opt_in": "Yes", "unsubscribe_status": "No", "customer_category": "Manufacturing", "lead_score": 86},
        ]
        pd.DataFrame(comm_rows).to_csv(p8, index=False)
    paths["customer_comm"] = p8

    return paths
