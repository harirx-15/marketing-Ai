import os
from pathlib import Path
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def create_document():
    doc = docx.Document()

    # Set 1 inch margins
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Styles
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Calibri'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(0x2D, 0x37, 0x48) # slate-800

    # =========================================================================
    # COVER / HEADER
    # =========================================================================
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(20)
    p_title.paragraph_format.space_after = Pt(4)
    run_title = p_title.add_run("MarketingFlow AI")
    run_title.font.name = 'Calibri'
    run_title.font.size = Pt(30)
    run_title.font.bold = True
    run_title.font.color.rgb = RGBColor(0x31, 0x2E, 0x81) # indigo-900

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(20)
    run_sub = p_sub.add_run("Universal Marketing Data Intelligence, Predictive Forecasting & Creative Automation Platform")
    run_sub.font.name = 'Calibri'
    run_sub.font.size = Pt(13)
    run_sub.font.italic = True
    run_sub.font.color.rgb = RGBColor(0x4F, 0x46, 0xE5) # indigo-600

    # Meta Table
    meta_table = doc.add_table(rows=4, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_data = [
        ("Project Name", "MarketingFlow AI (Enterprise Intelligence Suite)"),
        ("Prepared For", "Academic & Industry Technical Mentor Evaluation"),
        ("Core Stack", "React 18, TypeScript, Tailwind CSS, FastAPI, Python 3.14, SQLite, Google Gemini & Imagen 3"),
        ("Documentation Scope", "Product Utility, Architecture, Engineering Decisions, AI Capabilities & Technical Workflow"),
    ]
    for row_idx, (k, v) in enumerate(meta_data):
        row = meta_table.rows[row_idx]
        cell_k, cell_v = row.cells[0], row.cells[1]
        set_cell_background(cell_k, 'F1F5F9')
        set_cell_background(cell_v, 'F8FAFC')
        set_cell_margins(cell_k, top=80, bottom=80, left=120, right=120)
        set_cell_margins(cell_v, top=80, bottom=80, left=120, right=120)

        p_k = cell_k.paragraphs[0]
        r_k = p_k.add_run(k)
        r_k.bold = True
        r_k.font.size = Pt(9.5)
        r_k.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

        p_v = cell_v.paragraphs[0]
        r_v = p_v.add_run(v)
        r_v.font.size = Pt(9.5)
        r_v.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    doc.add_paragraph().paragraph_format.space_after = Pt(15)

    def add_heading_1(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(18)
        h.paragraph_format.space_after = Pt(6)
        r = h.add_run(text)
        r.font.name = 'Calibri'
        r.font.size = Pt(18)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0x1E, 0x1B, 0x4B) # indigo-950
        return h

    def add_heading_2(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        r = h.add_run(text)
        r.font.name = 'Calibri'
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0x37, 0x30, 0xA3) # indigo-800
        return h

    def add_heading_3(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.space_after = Pt(2)
        r = h.add_run(text)
        r.font.name = 'Calibri'
        r.font.size = Pt(12)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)
        return h

    def add_callout(text, title="Key Concept:"):
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.rows[0].cells[0]
        set_cell_background(cell, 'EEF2FF') # indigo-50
        set_cell_margins(cell, top=100, bottom=100, left=150, right=150)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r_title = p.add_run(f"{title} ")
        r_title.bold = True
        r_title.font.size = Pt(10)
        r_title.font.color.rgb = RGBColor(0x31, 0x2E, 0x81)
        r_body = p.add_run(text)
        r_body.font.size = Pt(10)
        r_body.font.color.rgb = RGBColor(0x37, 0x30, 0xA3)
        doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # =========================================================================
    # 1. EXECUTIVE SUMMARY
    # =========================================================================
    add_heading_1("1. Executive Summary & Purpose")
    doc.add_paragraph(
        "MarketingFlow AI is an end-to-end marketing intelligence, predictive forecasting, automated communication, "
        "and AI creative suite designed to bridge the severe gap between marketing data analysis and creative execution. "
        "In modern marketing operations, teams frequently struggle with fragmented tech stacks: one tool stores customer CRM data, "
        "another generates reports, a third drafts copy, a separate platform generates image banners, and yet another handles email dispatch. "
        "This fragmentation results in high cognitive load, data leakage, inconsistent brand messaging, and delayed campaign execution."
    )
    doc.add_paragraph(
        "MarketingFlow AI eliminates this fragmentation by combining automated dataset profiling, predictive machine learning forecasting, "
        "algorithmic customer segmentation, individualized AI communication generation, authorized dual-account Gmail sending, "
        "and a full AI Ad Studio (powered by Google Gemini and Google Imagen 3) inside a unified, privacy-first software system."
    )
    add_callout(
        "MarketingFlow AI turns raw spreadsheet data (leads, e-commerce transactions, ad expenditure) into revenue-generating "
        "marketing campaigns, individualized email outreach, and creative advertising assets in minutes without third-party data compromises.",
        title="Core Value Proposition:"
    )

    # =========================================================================
    # 2. KEY CAPABILITIES & USE CASES
    # =========================================================================
    add_heading_1("2. Core Application Modules & Capabilities")
    doc.add_paragraph(
        "The platform is organized into twelve high-performance interconnected modules accessible through a responsive navigation interface:"
    )

    modules_info = [
        ("Universal Data Lab", "Allows marketers to upload heterogeneous CSV and Excel datasets. The automated parsing engine inspects column schemas, calculates data quality scores, infers semantic roles (CRM leads, e-commerce, digital advertising, web analytics), and executes data cleaning operations (null imputation, deduplication, date normalization) with full auditing."),
        ("AI Marketing Analyst", "An interactive conversational AI assistant embedded into the data engine. Marketers can ask natural language questions ('Which channels drove the highest ROAS?', 'Identify top churn indicators') and receive statistical data summaries and recommended tactical growth actions."),
        ("Marketing Analytics Center", "Visual dashboard with interactive time-series charts, metric cards (Revenue, ROAS, CPA, CVR, AOV), channel performance comparisons, and cohort analysis."),
        ("Predictive Forecasting Center", "Machine learning forecasting engine implementing Holt-Winters Exponential Smoothing, ARIMA models, and linear trend algorithms to forecast revenue, conversions, and customer demand with 30, 60, and 90-day confidence intervals."),
        ("Customer Segmentation Hub", "Automated RFM (Recency, Frequency, Monetary) clustering and rule-based demographic grouping. Segments users into Champions, At-Risk, Loyalists, and New Customers to enable hyper-targeted campaigns."),
        ("Lead Intelligence & Lead Rescue", "Scoring engine calculating lead conversion likelihood (0-100%) and classifying leads as Hot, Warm, or Cold. Features an automated Lead Rescue mechanism that drafts rescue intervention plans for stalled high-value leads."),
        ("Campaign Intelligence & Automation Studio", "Event-driven workflow builder allowing teams to trigger multi-channel actions when customer behaviors occur (e.g., Abandoned Cart, Post-Purchase Welcome, Churn Alert) with frequency capping and suppression safeguards."),
        ("Personalized Customer Communications", "Direct communication pipeline that generates customer-specific emails using actual attributes from uploaded datasets (name, purchase history, last interaction date, location) rather than rigid generic templates."),
        ("Gmail Dual-Account SMTP Engine", "Real, authenticated Gmail sending integration supporting dual approved accounts (vjx001917@gmail.com, harirk15112003@gmail.com). Utilizes secure 16-character Google App Password authentication over STARTTLS (smtp.gmail.com:587) with backend encryption, recipient rate limits, duplicate prevention, and live delivery status logging."),
        ("AI Ad Studio & Creative Suite", "Universal marketing creative hub featuring 7 submodules: Content Studio, Blog Generator, Ad Copy Generator (Meta, Google Ads ≤30/≤90 char validation, LinkedIn, Instagram, YouTube), 5-way A/B Testing, AI Image Studio (Google Imagen 3), Ad Creative Canvas with text overlays, Campaign-in-a-Click, Social Media Suite, and Content Calendar."),
        ("Centralized Creative Library", "Persistent local repository storing generated images, ad copy, blogs, and social content with search, tagging, filtering, and previewing."),
        ("Scenario Simulator & Report Generator", "Interactive financial simulator testing budget reallocations across marketing channels and generating downloadable PDF, Excel, and Word executive reports."),
    ]

    for title, desc in modules_info:
        add_heading_2(title)
        doc.add_paragraph(desc)

    # =========================================================================
    # 3. HOW WE BUILT IT: TECHNICAL ARCHITECTURE
    # =========================================================================
    add_heading_1("3. How We Built It: Technical Architecture")
    doc.add_paragraph(
        "MarketingFlow AI was architected from the ground up using a modern, decoupled client-server architecture designed for high responsiveness, "
        "reproducible builds, rigorous data privacy, and modular extensibility."
    )

    add_heading_2("A. Technology Stack Overview")
    tech_table = doc.add_table(rows=6, cols=3)
    tech_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tech_headers = ["Layer", "Technology", "Architectural Purpose"]
    for i, h in enumerate(tech_headers):
        cell = tech_table.rows[0].cells[i]
        set_cell_background(cell, '1E1B4B')
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    tech_rows = [
        ("Frontend Client", "React 18, TypeScript, Vite, Tailwind CSS", "Single Page Application (SPA), component-driven UI, Lucide icons, responsive navigation, and canvas design tools."),
        ("Backend Server", "Python 3.14, FastAPI, Pydantic, Uvicorn", "High-performance asynchronous REST API, request payload validation, background tasks, and business logic execution."),
        ("Database Layer", "SQLite, SQLAlchemy ORM, Alembic", "Relational persistence with cascading foreign keys, ACID compliance, zero external infrastructure overhead, and schema versioning."),
        ("AI & Multimodal SDK", "Google GenAI SDK (google-genai)", "Structured JSON generation with Gemini 2.5 Flash and high-fidelity image synthesis/editing via Imagen 3."),
        ("Security Vault", "Cryptography (Fernet Symmetric Encryption)", "Zero plain-text credential storage; encrypted local secret stores for API keys and Gmail App Passwords."),
    ]
    for row_idx, data in enumerate(tech_rows, start=1):
        row = tech_table.rows[row_idx]
        for col_idx, val in enumerate(data):
            cell = row.cells[col_idx]
            bg = 'F8FAFC' if row_idx % 2 == 1 else 'FFFFFF'
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.size = Pt(9.5)
            if col_idx == 0:
                r.bold = True

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    add_heading_2("B. Frontend Engineering Highlights")
    doc.add_paragraph(
        "• Single-Page Architecture: Built with React Router v6 providing instant client-side tab switching without full-page reloads.\n"
        "• Type-Safe Contracts: Fully typed TypeScript interfaces in frontend/src/types/ matching backend Pydantic schemas, preventing runtime data contract bugs.\n"
        "• Responsive Modern UI: Styled with Tailwind CSS utilizing clean card layouts, badge states, loading spinners, and metric banners inspired by modern SaaS applications.\n"
        "• Real-Time Character Validation: In the Ad Copy Generator, Google Ads headlines and descriptions validate live against strict 30-character and 90-character search ad limits.\n"
        "• Interactive Creative Canvas: In the Ad Creative Studio, frontend components dynamically render customizable typography overlays, badge tags, and CTA buttons on top of AI-generated visuals."
    )

    add_heading_2("C. Backend Engineering & Data Flow")
    doc.add_paragraph(
        "• Asynchronous API Endpoints: FastAPI async routes deliver sub-second responses for analytical queries and stream large file downloads (PDF, Excel, Word, PNG) cleanly.\n"
        "• Modular Clean Architecture: Code is strictly partitioned into domain-driven packages:\n"
        "   - app/api/: REST route declarations and HTTP input handling\n"
        "   - app/ai/: Key manager, Gemini prompt builders, error handlers, Imagen 3 service\n"
        "   - app/analytics/: Data profiling, quality score calculation, metric aggregation\n"
        "   - app/communication/: Gmail SMTP dispatcher, suppression filters, recipient import\n"
        "   - app/forecasting/: Statistical time-series regression models\n"
        "   - app/models/: Relational SQLAlchemy database models\n"
        "• Dependency Injection: Database sessions are injected per-request using SQLAlchemy get_db generators with automatic cleanup on completion."
    )

    add_heading_2("D. Secure Secret Management")
    doc.add_paragraph(
        "A critical engineering requirement was strict security: API keys and email credentials must never be exposed to browser code, git history, or client logs. "
        "We implemented an encrypted local secret vault using Python's cryptography.fernet symmetric encryption. "
        "When an API key or 16-character Google App Password is saved, it is encrypted on disk (.mf_ai_secrets.enc) and masked before any status summary is sent to the client. "
        "Furthermore, fallback configuration is supported via backend environment variables (.env)."
    )

    # =========================================================================
    # 4. STEP-BY-STEP DATA & AI PIPELINE
    # =========================================================================
    add_heading_1("4. End-to-End Data & AI Pipeline")
    doc.add_paragraph(
        "The following step-by-step pipeline illustrates how a marketer uses MarketingFlow AI to transform raw customer data into live campaigns:"
    )

    pipeline_steps = [
        ("Step 1: Dataset Upload & Profiling", "The user uploads a CSV or Excel file into Universal Data Lab. The engine inspects columns, detects missing values, checks duplicate rows, and maps columns to canonical marketing metrics (e.g., 'Cust_Email' -> 'email', 'Gross_Spend' -> 'monetary')."),
        ("Step 2: AI Lead Scoring & Segmentation", "The lead intelligence engine calculates RFM scores and purchase recency, tagging high-intent leads. Users with abandoned checkouts or lapsed activity are flagged for rescue campaigns."),
        ("Step 3: Creative Campaign Ideation", "Inside Campaign-in-a-Click, the marketer enters the campaign objective. Gemini 2.5 Flash generates a complete 360-degree campaign: narrative concepts, headlines, email copy, and AI image prompts."),
        ("Step 4: High-Definition Visual Generation", "The AI Image Studio takes the generated prompt and calls Google Imagen 3 (imagen-3.0-generate-002) to synthesize photorealistic product visuals at custom aspect ratios (1:1, 4:5, 9:16, 16:9). Images are stored safely in storage/marketing_creatives/ and cataloged in SQLite."),
        ("Step 5: Personalized Outreach & Dispatch", "The communication module matches recipients from the uploaded dataset with personalized email text. Using authenticated Gmail SMTP (smtp.gmail.com:587 STARTTLS), emails are dispatched safely respecting rate limits and suppression lists."),
        ("Step 6: Content Calendar & KPI Tracking", "Assets and scheduled dates are placed on the interactive Content Calendar for team visibility, while conversion forecasts predict revenue outcomes."),
    ]

    for step_title, step_desc in pipeline_steps:
        add_heading_3(step_title)
        doc.add_paragraph(step_desc)

    # =========================================================================
    # 5. TESTING, VERIFICATION & QUALITY ASSURANCE
    # =========================================================================
    add_heading_1("5. Testing, Verification & Quality Assurance")
    doc.add_paragraph(
        "To ensure production-grade reliability, the entire codebase undergoes rigorous automated test verification:"
    )
    doc.add_paragraph(
        "• Backend Test Suite: 17 comprehensive automated Pytest test cases verify:\n"
        "   - Workspace data isolation and tenant boundary enforcement\n"
        "   - CSV/Excel file parsers, classification, quality reports, and data cleaning operations\n"
        "   - AI key encryption, storage, and classified error handling (quota, invalid key, network timeout)\n"
        "   - Dual Gmail OAuth accounts and Gmail SMTP App Password authentication\n"
        "   - Multi-recipient email dispatching, suppression checks, duplicate prevention, and activity logging\n"
        "   - AI Ad Studio lifecycle: model listing, content transform, blog SEO generation & export, ad copy character constraints, and calendar CRUD.\n"
        "• Results: 100% of test suites passed (17 of 17 tests passed in 7.84 seconds).\n"
        "• Frontend Production Build: Built with 'tsc -b && vite build' — transformed 2,209 modules with 0 compilation errors."
    )

    # =========================================================================
    # 6. CONCLUSION & MENTOR TALKING POINTS
    # =========================================================================
    add_heading_1("6. Key Summary & Mentor Presentation Points")
    doc.add_paragraph(
        "When explaining MarketingFlow AI to your mentor, emphasize these four core engineering achievements:"
    )
    doc.add_paragraph(
        "1. Full-Stack Cohesion: This is not just a mockup or UI prototype; it is a fully functioning full-stack application connecting real statistical algorithms, live SQLite database persistence, and external Google AI APIs.\n"
        "2. Real-World Practical Utility: It solves a genuine business problem by connecting analytical customer data directly to personalized communication and creative asset generation.\n"
        "3. Security-First Architecture: Secrets are encrypted on the backend with Fernet symmetric cryptography, Google App Passwords protect email dispatch, and zero credentials leak to the browser.\n"
        "4. Scalable Multimodal AI: Integrates text reasoning (Gemini 2.5 Flash) and state-of-the-art image synthesis (Imagen 3) with intelligent fallbacks (local statistical algorithms and Ollama)."
    )

    # Footer note
    p_footer = doc.add_paragraph()
    p_footer.paragraph_format.space_before = Pt(30)
    p_footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_foot = p_footer.add_run("— MarketingFlow AI Project Documentation • Generated for Academic & Professional Review —")
    r_foot.font.size = Pt(9)
    r_foot.font.italic = True
    r_foot.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    # Save to both root and docs directory
    out_root = Path("c:/marketing/MarketingFlow_AI_Project_Documentation.docx")
    out_docs = Path("c:/marketing/docs/MarketingFlow_AI_Project_Documentation.docx")
    out_docs.parent.mkdir(parents=True, exist_ok=True)
    
    doc.save(str(out_root))
    doc.save(str(out_docs))
    print(f"Document successfully created at:\n- {out_root}\n- {out_docs}")

if __name__ == "__main__":
    create_document()
