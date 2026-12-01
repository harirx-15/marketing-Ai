from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
import logging
import mimetypes
from pathlib import Path
from typing import Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.cloudflare_ai import get_effective_cloudflare_credentials
from app.ai.creative_service import (
    DEFAULT_TEXT_MODEL,
    generate_ab_testing_variations,
    generate_ad_creative_concept,
    generate_complete_campaign_package,
    generate_content_studio_item,
    generate_full_blog,
    generate_platform_ad_copy,
    generate_social_media_pack,
    regenerate_blog_section,
    regenerate_campaign_element,
    transform_content_action,
)
from app.ai.error_handler import AIProviderError
from app.ai.image_studio_service import (
    DEFAULT_IMAGE_MODEL,
    SUPPORTED_IMAGE_MODELS,
    edit_marketing_image_with_ai,
    generate_marketing_images,
    get_active_default_image_model,
)
from app.ai.key_manager import get_effective_api_key
from app.core.config import get_settings
from app.database.session import get_db
from app.models.models import (
    AdCopyGroup,
    BlogArticle,
    CampaignPackage,
    ContentCalendarItem,
    CreativeAsset,
    Workspace,
)

logger = logging.getLogger("marketingflow.ad_studio_api")
router = APIRouter(prefix="/api/ad-studio", tags=["AI Ad Studio"])


def _verify_workspace(db: Session, workspace_id: int) -> Workspace:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail=f"Workspace #{workspace_id} not found.")
    return ws


# ==============================================================================
# SCHEMAS
# ==============================================================================

class ContentGenerateRequest(BaseModel):
    workspace_id: int
    brand_name: str = ""
    product_service: str = ""
    target_audience: str = ""
    industry: str = ""
    campaign_objective: str = ""
    platform: str = "Universal"
    content_type: str = "Social media post"
    tone: str = "Professional"
    keywords: str = ""
    language: str = "English"
    cta: str = ""
    additional_instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class ContentTransformRequest(BaseModel):
    action: str  # rewrite, shorten, expand, change_tone, translate, improve_seo
    current_content: str
    target_param: str = ""
    instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class BlogGenerateRequest(BaseModel):
    workspace_id: int
    topic: str
    blog_title: str = ""
    brand_name: str = ""
    industry: str = ""
    target_audience: str = ""
    primary_keyword: str = ""
    secondary_keywords: list[str] = Field(default_factory=list)
    search_intent: str = "Informational"
    blog_length: str = "medium"
    tone: str = "Professional"
    language: str = "English"
    article_type: str = "SEO blog"
    cta: str = ""
    reference_url: str = ""
    additional_context: str = ""
    model: str = DEFAULT_TEXT_MODEL


class BlogSectionRegenerateRequest(BaseModel):
    section_name: str
    blog_context: dict[str, Any]
    specific_heading: str = ""
    instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class BlogSaveRequest(BaseModel):
    workspace_id: int
    id: int | None = None
    title: str
    brand_name: str = ""
    topic: str = ""
    industry: str = ""
    target_audience: str = ""
    primary_keyword: str = ""
    secondary_keywords: list[str] = Field(default_factory=list)
    search_intent: str = "Informational"
    blog_type: str = "SEO blog"
    article_length: str = "medium"
    tone: str = "Professional"
    language: str = "English"
    seo_title: str = ""
    meta_description: str = ""
    slug: str = ""
    headlines: list[str] = Field(default_factory=list)
    outline: list[dict[str, Any]] = Field(default_factory=list)
    introduction: str = ""
    content_markdown: str = ""
    key_takeaways: list[str] = Field(default_factory=list)
    faq: list[dict[str, Any]] = Field(default_factory=list)
    cta: str = ""
    suggested_internal_links: list[dict[str, Any]] = Field(default_factory=list)
    featured_image_prompt: str = ""
    social_captions: dict[str, Any] = Field(default_factory=dict)
    fact_checking_notes: str = ""
    word_count: int = 0
    reading_time_minutes: int = 0
    status: str = "draft"


class AdCopyGenerateRequest(BaseModel):
    workspace_id: int
    brand_name: str = ""
    product_service: str = ""
    product_benefits: str = ""
    target_audience: str = ""
    platform: str = "meta"
    campaign_objective: str = "Conversions"
    offer: str = ""
    price: str = ""
    cta: str = "Learn More"
    tone: str = "Persuasive"
    character_limit: int = 0
    keywords: str = ""
    competitor_positioning: str = ""
    additional_instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class AdCopyABRequest(BaseModel):
    workspace_id: int
    brand_name: str = ""
    product_service: str = ""
    product_benefits: str = ""
    target_audience: str = ""
    platform: str = "Meta Ads"
    offer: str = ""
    cta: str = "Get Started"
    additional_instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class AdCopySaveRequest(BaseModel):
    workspace_id: int
    id: int | None = None
    title: str = "Untitled Ad Group"
    brand_name: str = ""
    product_service: str = ""
    target_audience: str = ""
    platform: str = "meta"
    campaign_objective: str = "Conversions"
    offer: str = ""
    price: str = ""
    tone: str = "Persuasive"
    cta: str = ""
    character_limit: int = 0
    competitor_positioning: str = ""
    variations: list[dict[str, Any]] = Field(default_factory=list)


class ImageGenerateRequest(BaseModel):
    workspace_id: int
    prompt: str
    brand_name: str = ""
    product_service: str = ""
    campaign_objective: str = ""
    target_audience: str = ""
    platform: str = "Instagram"
    aspect_ratio: str = "1:1"
    visual_style: str = "photorealistic"
    color_palette: str = ""
    text_to_include: str = ""
    cta_text: str = ""
    additional_instructions: str = ""
    number_of_images: int = 1
    model: str = DEFAULT_IMAGE_MODEL
    campaign_name: str = ""
    tags: str = "ad, creative"


class ImageEditRequest(BaseModel):
    workspace_id: int
    source_asset_id: int | None = None
    edit_instructions: str
    aspect_ratio: str = "1:1"
    visual_style: str = "photorealistic"
    model: str = DEFAULT_IMAGE_MODEL


class CreativeConceptRequest(BaseModel):
    workspace_id: int
    creative_type: str = "product_ad"
    brand_name: str = ""
    product_service: str = ""
    offer: str = ""
    target_audience: str = ""
    platform_format: str = "Instagram Square (1:1)"
    brand_colors: str = ""
    additional_notes: str = ""
    model: str = DEFAULT_TEXT_MODEL


class CampaignGenerateRequest(BaseModel):
    workspace_id: int
    brand_name: str
    product_service: str
    campaign_objective: str
    target_audience: str
    duration: str = "30 days"
    budget: str = ""
    offer: str = ""
    platform: str = "cross-platform"
    tone: str = "Professional"
    market_location: str = "Global"
    additional_instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class CampaignRegenerateElementRequest(BaseModel):
    element_type: str
    campaign_context: dict[str, Any]
    instructions: str = ""
    model: str = DEFAULT_TEXT_MODEL


class CampaignSaveRequest(BaseModel):
    workspace_id: int
    id: int | None = None
    campaign_name: str
    brand_name: str = ""
    product_service: str = ""
    campaign_objective: str = ""
    target_audience: str = ""
    duration: str = "30 days"
    budget: str = ""
    market_location: str = ""
    tone: str = "Professional"
    platform: str = "cross-platform"
    strategy: dict[str, Any] = Field(default_factory=dict)
    headlines: list[str] = Field(default_factory=list)
    ad_copy: list[dict[str, Any]] = Field(default_factory=list)
    social_posts: list[dict[str, Any]] = Field(default_factory=list)
    blog_draft: dict[str, Any] = Field(default_factory=dict)
    email_draft: dict[str, Any] = Field(default_factory=dict)
    image_prompts: list[dict[str, Any]] = Field(default_factory=list)
    cta_variations: list[str] = Field(default_factory=list)
    schedule_recommendation: list[dict[str, Any]] = Field(default_factory=list)
    ab_testing_strategy: str = ""
    kpis_to_monitor: list[str] = Field(default_factory=list)
    status: str = "draft"


class SocialPackRequest(BaseModel):
    workspace_id: int
    brand_name: str = ""
    product_service: str = ""
    target_audience: str = ""
    platforms: list[str] = Field(default_factory=list)
    pack_type: str = "weekly"
    objective: str = "Engagement"
    tone: str = "Conversational"
    topics_or_theme: str = ""
    cta: str = ""
    model: str = DEFAULT_TEXT_MODEL


class LibraryAssetSaveRequest(BaseModel):
    workspace_id: int
    id: int | None = None
    title: str
    brand_name: str = ""
    product_service: str = ""
    asset_type: str
    platform: str = "universal"
    campaign_name: str = ""
    prompt: str = ""
    content_text: str = ""
    content_json: dict[str, Any] = Field(default_factory=dict)
    image_path: str = ""
    image_url: str = ""
    thumbnail_url: str = ""
    aspect_ratio: str = "1:1"
    visual_style: str = ""
    model_used: str = ""
    status: str = "ready"
    tags: str = ""
    is_favorite: bool = False


class CalendarItemSaveRequest(BaseModel):
    workspace_id: int
    id: int | None = None
    title: str
    content_type: str = "social_post"
    platform: str = "instagram"
    scheduled_date: str
    time_slot: str = "10:00"
    status: str = "draft"
    campaign_name: str = ""
    copy_text: str = ""
    image_asset_id: int | None = None
    image_url: str = ""
    notes: str = ""


# ==============================================================================
# 1. MODEL INFO & CAPABILITIES
# ==============================================================================

@router.get("/models")
def get_creative_studio_models(db: Session = Depends(get_db)):
    api_key, key_src = get_effective_api_key("google_ai_studio")
    cf_token, cf_account_id, _ = get_effective_cloudflare_credentials(db)
    return {
        "api_key_configured": bool(api_key),
        "api_key_source": key_src,
        "cloudflare_configured": bool(cf_token),
        "cloudflare_account_id_configured": bool(cf_account_id),
        "image_provider_ready": bool(cf_token and cf_account_id) or bool(api_key),
        "text_models": [
            {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash (Fast & High Quality)", "is_default": True},
            {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro (Deep Strategy & Complex Content)", "is_default": False},
            {"id": "gemini-2.0-flash", "label": "Gemini 2.0 Flash", "is_default": False},
        ],
        "image_models": SUPPORTED_IMAGE_MODELS,
        "default_text_model": DEFAULT_TEXT_MODEL,
        "default_image_model": get_active_default_image_model(db),
        "supported_aspect_ratios": [
            {"value": "1:1", "label": "1:1 — Square (Instagram / Facebook Feed)"},
            {"value": "4:5", "label": "4:5 — Portrait (Instagram Feed / Mobile Ads)"},
            {"value": "9:16", "label": "9:16 — Vertical Story / Reels / TikTok"},
            {"value": "16:9", "label": "16:9 — Landscape (YouTube / Display Banner)"},
            {"value": "3:2", "label": "3:2 — Standard Landscape"},
        ],
        "visual_styles": [
            "Photorealistic",
            "Product photography",
            "Cinematic",
            "Minimalist",
            "Modern",
            "Luxury",
            "Corporate",
            "Editorial",
            "3D render",
            "Illustration",
            "Anime",
            "Vintage",
            "Bold typography",
            "Indian commercial advertising style",
        ],
    }


# ==============================================================================
# 2. CONTENT STUDIO ENDPOINTS
# ==============================================================================

@router.post("/content/generate")
def api_generate_content(req: ContentGenerateRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_content_studio_item(
            brand_name=req.brand_name,
            product_service=req.product_service,
            target_audience=req.target_audience,
            industry=req.industry,
            campaign_objective=req.campaign_objective,
            platform=req.platform,
            content_type=req.content_type,
            tone=req.tone,
            keywords=req.keywords,
            language=req.language,
            cta=req.cta,
            additional_instructions=req.additional_instructions,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Content generation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/content/transform")
def api_transform_content(req: ContentTransformRequest):
    try:
        res = transform_content_action(
            action=req.action,
            current_content=req.current_content,
            target_param=req.target_param,
            instructions=req.instructions,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Content transform error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ==============================================================================
# 3. BLOG GENERATOR ENDPOINTS
# ==============================================================================

@router.post("/blog/generate")
def api_generate_blog(req: BlogGenerateRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_full_blog(
            topic=req.topic,
            blog_title=req.blog_title,
            brand_name=req.brand_name,
            industry=req.industry,
            target_audience=req.target_audience,
            primary_keyword=req.primary_keyword,
            secondary_keywords=req.secondary_keywords,
            search_intent=req.search_intent,
            blog_length=req.blog_length,
            tone=req.tone,
            language=req.language,
            article_type=req.article_type,
            cta=req.cta,
            reference_url=req.reference_url,
            additional_context=req.additional_context,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Blog generation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/blog/regenerate-section")
def api_regenerate_blog_section(req: BlogSectionRegenerateRequest):
    try:
        res = regenerate_blog_section(
            section_name=req.section_name,
            blog_context=req.blog_context,
            specific_heading=req.specific_heading,
            instructions=req.instructions,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Blog section regen error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/blog/save")
def api_save_blog(req: BlogSaveRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    article = None
    if req.id:
        article = db.query(BlogArticle).filter(BlogArticle.id == req.id, BlogArticle.workspace_id == req.workspace_id).first()

    if not article:
        article = BlogArticle(workspace_id=req.workspace_id, title=req.title)
        db.add(article)

    article.title = req.title
    article.brand_name = req.brand_name
    article.topic = req.topic
    article.industry = req.industry
    article.target_audience = req.target_audience
    article.primary_keyword = req.primary_keyword
    article.secondary_keywords_json = json.dumps(req.secondary_keywords)
    article.search_intent = req.search_intent
    article.blog_type = req.blog_type
    article.article_length = req.article_length
    article.tone = req.tone
    article.language = req.language
    article.seo_title = req.seo_title
    article.meta_description = req.meta_description
    article.slug = req.slug
    article.headlines_json = json.dumps(req.headlines)
    article.outline_json = json.dumps(req.outline)
    article.introduction = req.introduction
    article.content_markdown = req.content_markdown
    article.key_takeaways_json = json.dumps(req.key_takeaways)
    article.faq_json = json.dumps(req.faq)
    article.cta = req.cta
    article.suggested_internal_links_json = json.dumps(req.suggested_internal_links)
    article.featured_image_prompt = req.featured_image_prompt
    article.social_captions_json = json.dumps(req.social_captions)
    article.fact_checking_notes = req.fact_checking_notes
    article.word_count = req.word_count or len(req.content_markdown.split())
    article.reading_time_minutes = req.reading_time_minutes or max(1, round(article.word_count / 220))
    article.status = req.status

    db.commit()
    db.refresh(article)
    return {"success": True, "id": article.id, "message": "Blog article saved successfully."}


@router.get("/blog")
def api_list_blogs(workspace_id: int, db: Session = Depends(get_db)):
    _verify_workspace(db, workspace_id)
    items = db.query(BlogArticle).filter(BlogArticle.workspace_id == workspace_id).order_by(BlogArticle.updated_at.desc()).all()
    return {
        "blogs": [
            {
                "id": b.id,
                "title": b.title,
                "seo_title": b.seo_title,
                "brand_name": b.brand_name,
                "primary_keyword": b.primary_keyword,
                "blog_type": b.blog_type,
                "word_count": b.word_count,
                "status": b.status,
                "updated_at": b.updated_at.isoformat(),
            }
            for b in items
        ]
    }


@router.get("/blog/{blog_id}")
def api_get_blog(blog_id: int, db: Session = Depends(get_db)):
    b = db.query(BlogArticle).filter(BlogArticle.id == blog_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Blog article not found.")
    return {
        "id": b.id,
        "workspace_id": b.workspace_id,
        "title": b.title,
        "brand_name": b.brand_name,
        "topic": b.topic,
        "industry": b.industry,
        "target_audience": b.target_audience,
        "primary_keyword": b.primary_keyword,
        "secondary_keywords": json.loads(b.secondary_keywords_json or "[]"),
        "search_intent": b.search_intent,
        "blog_type": b.blog_type,
        "article_length": b.article_length,
        "tone": b.tone,
        "language": b.language,
        "seo_title": b.seo_title,
        "meta_description": b.meta_description,
        "slug": b.slug,
        "headlines": json.loads(b.headlines_json or "[]"),
        "outline": json.loads(b.outline_json or "[]"),
        "introduction": b.introduction,
        "content_markdown": b.content_markdown,
        "key_takeaways": json.loads(b.key_takeaways_json or "[]"),
        "faq": json.loads(b.faq_json or "[]"),
        "cta": b.cta,
        "suggested_internal_links": json.loads(b.suggested_internal_links_json or "[]"),
        "featured_image_prompt": b.featured_image_prompt,
        "social_captions": json.loads(b.social_captions_json or "{}"),
        "fact_checking_notes": b.fact_checking_notes,
        "word_count": b.word_count,
        "reading_time_minutes": b.reading_time_minutes,
        "status": b.status,
        "created_at": b.created_at.isoformat(),
        "updated_at": b.updated_at.isoformat(),
    }


@router.delete("/blog/{blog_id}")
def api_delete_blog(blog_id: int, db: Session = Depends(get_db)):
    b = db.query(BlogArticle).filter(BlogArticle.id == blog_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Blog not found.")
    db.delete(b)
    db.commit()
    return {"success": True, "message": "Blog deleted."}


@router.get("/blog/{blog_id}/export")
def api_export_blog(blog_id: int, format: str = "markdown", db: Session = Depends(get_db)):
    b = db.query(BlogArticle).filter(BlogArticle.id == blog_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Blog not found.")

    clean_slug = b.slug or "blog_article"
    if format == "html":
        # Format clean HTML document
        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{b.seo_title or b.title}</title>
<meta name="description" content="{b.meta_description}">
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; max-width: 800px; margin: 40px auto; padding: 0 20px; color: #1e293b; }}
h1, h2, h3 {{ color: #0f172a; margin-top: 1.5em; }}
h1 {{ font-size: 2.2em; border-bottom: 2px solid #e2e8f0; padding-bottom: 0.3em; }}
.meta-box {{ background: #f8fafc; border-left: 4px solid #4f46e5; padding: 15px; margin: 20px 0; border-radius: 4px; }}
.cta-box {{ background: #eef2ff; border: 1px solid #c7d2fe; padding: 20px; margin: 30px 0; border-radius: 8px; text-align: center; }}
</style>
</head>
<body>
<h1>{b.seo_title or b.title}</h1>
<div class="meta-box">
  <p><strong>Primary Keyword:</strong> {b.primary_keyword} | <strong>Target Audience:</strong> {b.target_audience}</p>
  <p><strong>Meta Description:</strong> {b.meta_description}</p>
</div>
<div>{b.content_markdown.replace(chr(10), '<br/>')}</div>
<div class="cta-box">
  <h3>Next Steps</h3>
  <p>{b.cta}</p>
</div>
</body>
</html>"""
        return Response(content=html_content, media_type="text/html", headers={"Content-Disposition": f'attachment; filename="{clean_slug}.html"'})
    else:
        # Default Markdown export
        md_content = f"""# {b.seo_title or b.title}

> **Meta Description:** {b.meta_description}  
> **Primary Keyword:** {b.primary_keyword}  
> **Target Audience:** {b.target_audience}  
> **Word Count:** {b.word_count} words  

---

{b.content_markdown}

---

### Key Takeaways
{chr(10).join(f"- {t}" for t in json.loads(b.key_takeaways_json or "[]"))}

### Call to Action
{b.cta}

---
*Generated by MarketingFlow AI Ad Studio*
"""
        return Response(content=md_content, media_type="text/markdown", headers={"Content-Disposition": f'attachment; filename="{clean_slug}.md"'})


# ==============================================================================
# 4. AD COPY & A/B TESTING ENDPOINTS
# ==============================================================================

@router.post("/ad-copy/generate")
def api_generate_ad_copy(req: AdCopyGenerateRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_platform_ad_copy(
            brand_name=req.brand_name,
            product_service=req.product_service,
            product_benefits=req.product_benefits,
            target_audience=req.target_audience,
            platform=req.platform,
            campaign_objective=req.campaign_objective,
            offer=req.offer,
            price=req.price,
            cta=req.cta,
            tone=req.tone,
            character_limit=req.character_limit,
            keywords=req.keywords,
            competitor_positioning=req.competitor_positioning,
            additional_instructions=req.additional_instructions,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Ad copy generation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/ad-copy/ab-testing")
def api_generate_ad_ab(req: AdCopyABRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_ab_testing_variations(
            brand_name=req.brand_name,
            product_service=req.product_service,
            product_benefits=req.product_benefits,
            target_audience=req.target_audience,
            platform=req.platform,
            offer=req.offer,
            cta=req.cta,
            additional_instructions=req.additional_instructions,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Ad copy A/B test generation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/ad-copy/save")
def api_save_ad_copy_group(req: AdCopySaveRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    group = None
    if req.id:
        group = db.query(AdCopyGroup).filter(AdCopyGroup.id == req.id, AdCopyGroup.workspace_id == req.workspace_id).first()
    if not group:
        group = AdCopyGroup(workspace_id=req.workspace_id)
        db.add(group)

    group.title = req.title
    group.brand_name = req.brand_name
    group.product_service = req.product_service
    group.target_audience = req.target_audience
    group.platform = req.platform
    group.campaign_objective = req.campaign_objective
    group.offer = req.offer
    group.price = req.price
    group.tone = req.tone
    group.cta = req.cta
    group.character_limit = req.character_limit
    group.competitor_positioning = req.competitor_positioning
    group.variations_json = json.dumps(req.variations)

    db.commit()
    db.refresh(group)
    return {"success": True, "id": group.id, "message": "Ad copy group saved."}


@router.get("/ad-copy")
def api_list_ad_copy(workspace_id: int, db: Session = Depends(get_db)):
    _verify_workspace(db, workspace_id)
    groups = db.query(AdCopyGroup).filter(AdCopyGroup.workspace_id == workspace_id).order_by(AdCopyGroup.updated_at.desc()).all()
    return {
        "groups": [
            {
                "id": g.id,
                "title": g.title,
                "brand_name": g.brand_name,
                "platform": g.platform,
                "campaign_objective": g.campaign_objective,
                "variations_count": len(json.loads(g.variations_json or "[]")),
                "updated_at": g.updated_at.isoformat(),
            }
            for g in groups
        ]
    }


@router.delete("/ad-copy/{group_id}")
def api_delete_ad_copy(group_id: int, db: Session = Depends(get_db)):
    g = db.query(AdCopyGroup).filter(AdCopyGroup.id == group_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Ad copy group not found.")
    db.delete(g)
    db.commit()
    return {"success": True, "message": "Ad copy deleted."}


# ==============================================================================
# 5. AI IMAGE STUDIO ENDPOINTS
# ==============================================================================

def _raise_provider_http_error(exc: AIProviderError) -> None:
    detail = f"{exc.message} {exc.action_hint}".strip()
    status_map = {
        "missing_key": 400,
        "missing_account_id": 400,
        "invalid_key": 400,
        "invalid_request": 400,
        "invalid_model": 400,
        "permission_denied": 403,
        "quota_exceeded": 429,
        "network_error": 502,
    }
    raise HTTPException(status_code=status_map.get(exc.error_code, 500), detail=detail)


@router.post("/images/generate")
def api_generate_images(req: ImageGenerateRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_marketing_images(
            db=db,
            workspace_id=req.workspace_id,
            prompt=req.prompt,
            brand_name=req.brand_name,
            product_service=req.product_service,
            campaign_objective=req.campaign_objective,
            target_audience=req.target_audience,
            platform=req.platform,
            aspect_ratio=req.aspect_ratio,
            visual_style=req.visual_style,
            color_palette=req.color_palette,
            text_to_include=req.text_to_include,
            cta_text=req.cta_text,
            additional_instructions=req.additional_instructions,
            number_of_images=req.number_of_images,
            model=req.model,
            campaign_name=req.campaign_name,
            tags=req.tags,
        )
        return {"success": True, "images": res}
    except AIProviderError as exc:
        _raise_provider_http_error(exc)
    except Exception as exc:
        logger.exception("Image generation API error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/images/edit")
def api_edit_image(req: ImageEditRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = edit_marketing_image_with_ai(
            db=db,
            workspace_id=req.workspace_id,
            source_asset_id=req.source_asset_id,
            edit_instructions=req.edit_instructions,
            aspect_ratio=req.aspect_ratio,
            visual_style=req.visual_style,
            model=req.model,
        )
        return {"success": True, "image": res}
    except AIProviderError as exc:
        _raise_provider_http_error(exc)
    except Exception as exc:
        logger.exception("Image edit API error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/images/upload-and-edit")
async def api_upload_and_edit_image(
    workspace_id: int = Form(...),
    edit_instructions: str = Form(...),
    aspect_ratio: str = Form("1:1"),
    visual_style: str = Form("photorealistic"),
    model: str = Form(DEFAULT_IMAGE_MODEL),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    _verify_workspace(db, workspace_id)
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Uploaded file exceeds 15MB limit.")
    try:
        res = edit_marketing_image_with_ai(
            db=db,
            workspace_id=workspace_id,
            source_asset_id=None,
            edit_instructions=edit_instructions,
            uploaded_image_bytes=data,
            original_filename=file.filename or "uploaded.png",
            aspect_ratio=aspect_ratio,
            visual_style=visual_style,
            model=model,
        )
        return {"success": True, "image": res}
    except AIProviderError as exc:
        _raise_provider_http_error(exc)
    except Exception as exc:
        logger.exception("Image upload & edit error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/images/file/{workspace_id}/{sub_dir}/{file_name}")
def api_serve_image_file(workspace_id: int, sub_dir: str, file_name: str):
    # Path traversal protection
    clean_sub = Path(sub_dir).name
    clean_file = Path(file_name).name
    base_dir = get_settings().creatives_dir / str(workspace_id) / clean_sub
    full_path = (base_dir / clean_file).resolve()

    if not str(full_path).startswith(str(get_settings().creatives_dir.resolve())):
        raise HTTPException(status_code=403, detail="Access denied.")
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found.")

    mime_type, _ = mimetypes.guess_type(str(full_path))
    return FileResponse(str(full_path), media_type=mime_type or "image/png")


# ==============================================================================
# 6. AD CREATIVE CONCEPT (OVERLAY CANVAS)
# ==============================================================================

@router.post("/creative-concept/generate")
def api_generate_creative_concept(req: CreativeConceptRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_ad_creative_concept(
            creative_type=req.creative_type,
            brand_name=req.brand_name,
            product_service=req.product_service,
            offer=req.offer,
            target_audience=req.target_audience,
            platform_format=req.platform_format,
            brand_colors=req.brand_colors,
            additional_notes=req.additional_notes,
            model=req.model,
        )
        return {"success": True, "concept": res}
    except Exception as exc:
        logger.exception("Creative concept error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ==============================================================================
# 7. CAMPAIGN-IN-A-CLICK ENDPOINTS
# ==============================================================================

@router.post("/campaign/generate")
def api_generate_campaign(req: CampaignGenerateRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_complete_campaign_package(
            brand_name=req.brand_name,
            product_service=req.product_service,
            campaign_objective=req.campaign_objective,
            target_audience=req.target_audience,
            duration=req.duration,
            budget=req.budget,
            offer=req.offer,
            platform=req.platform,
            tone=req.tone,
            market_location=req.market_location,
            additional_instructions=req.additional_instructions,
            model=req.model,
        )
        return {"success": True, "campaign": res}
    except Exception as exc:
        logger.exception("Campaign generation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/campaign/regenerate-element")
def api_regenerate_campaign_element(req: CampaignRegenerateElementRequest):
    try:
        res = regenerate_campaign_element(
            element_type=req.element_type,
            campaign_context=req.campaign_context,
            instructions=req.instructions,
            model=req.model,
        )
        return {"success": True, "data": res}
    except Exception as exc:
        logger.exception("Campaign element regen error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/campaign/save")
def api_save_campaign(req: CampaignSaveRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    pkg = None
    if req.id:
        pkg = db.query(CampaignPackage).filter(CampaignPackage.id == req.id, CampaignPackage.workspace_id == req.workspace_id).first()
    if not pkg:
        pkg = CampaignPackage(workspace_id=req.workspace_id, campaign_name=req.campaign_name)
        db.add(pkg)

    pkg.campaign_name = req.campaign_name
    pkg.brand_name = req.brand_name
    pkg.product_service = req.product_service
    pkg.campaign_objective = req.campaign_objective
    pkg.target_audience = req.target_audience
    pkg.duration = req.duration
    pkg.budget = req.budget
    pkg.market_location = req.market_location
    pkg.tone = req.tone
    pkg.platform = req.platform
    pkg.strategy_json = json.dumps(req.strategy)
    pkg.headlines_json = json.dumps(req.headlines)
    pkg.ad_copy_json = json.dumps(req.ad_copy)
    pkg.social_posts_json = json.dumps(req.social_posts)
    pkg.blog_draft_json = json.dumps(req.blog_draft)
    pkg.email_draft_json = json.dumps(req.email_draft)
    pkg.image_prompts_json = json.dumps(req.image_prompts)
    pkg.cta_variations_json = json.dumps(req.cta_variations)
    pkg.schedule_recommendation_json = json.dumps(req.schedule_recommendation)
    pkg.ab_testing_strategy = req.ab_testing_strategy
    pkg.kpis_to_monitor_json = json.dumps(req.kpis_to_monitor)
    pkg.status = req.status

    db.commit()
    db.refresh(pkg)
    return {"success": True, "id": pkg.id, "message": "Campaign package saved."}


@router.get("/campaigns")
def api_list_campaigns(workspace_id: int, db: Session = Depends(get_db)):
    _verify_workspace(db, workspace_id)
    pkgs = db.query(CampaignPackage).filter(CampaignPackage.workspace_id == workspace_id).order_by(CampaignPackage.updated_at.desc()).all()
    return {
        "campaigns": [
            {
                "id": p.id,
                "campaign_name": p.campaign_name,
                "brand_name": p.brand_name,
                "campaign_objective": p.campaign_objective,
                "duration": p.duration,
                "status": p.status,
                "updated_at": p.updated_at.isoformat(),
            }
            for p in pkgs
        ]
    }


@router.get("/campaigns/{campaign_id}")
def api_get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    p = db.query(CampaignPackage).filter(CampaignPackage.id == campaign_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {
        "id": p.id,
        "workspace_id": p.workspace_id,
        "campaign_name": p.campaign_name,
        "brand_name": p.brand_name,
        "product_service": p.product_service,
        "campaign_objective": p.campaign_objective,
        "target_audience": p.target_audience,
        "duration": p.duration,
        "budget": p.budget,
        "market_location": p.market_location,
        "tone": p.tone,
        "platform": p.platform,
        "strategy": json.loads(p.strategy_json or "{}"),
        "headlines": json.loads(p.headlines_json or "[]"),
        "ad_copy": json.loads(p.ad_copy_json or "[]"),
        "social_posts": json.loads(p.social_posts_json or "[]"),
        "blog_draft": json.loads(p.blog_draft_json or "{}"),
        "email_draft": json.loads(p.email_draft_json or "{}"),
        "image_prompts": json.loads(p.image_prompts_json or "[]"),
        "cta_variations": json.loads(p.cta_variations_json or "[]"),
        "schedule_recommendation": json.loads(p.schedule_recommendation_json or "[]"),
        "ab_testing_strategy": p.ab_testing_strategy,
        "kpis_to_monitor": json.loads(p.kpis_to_monitor_json or "[]"),
        "status": p.status,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
    }


@router.delete("/campaigns/{campaign_id}")
def api_delete_campaign(campaign_id: int, db: Session = Depends(get_db)):
    p = db.query(CampaignPackage).filter(CampaignPackage.id == campaign_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    db.delete(p)
    db.commit()
    return {"success": True, "message": "Campaign package deleted."}


# ==============================================================================
# 8. SOCIAL MEDIA PACK ENDPOINT
# ==============================================================================

@router.post("/social/generate")
def api_generate_social_pack(req: SocialPackRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    try:
        res = generate_social_media_pack(
            brand_name=req.brand_name,
            product_service=req.product_service,
            target_audience=req.target_audience,
            platforms=req.platforms,
            pack_type=req.pack_type,
            objective=req.objective,
            tone=req.tone,
            topics_or_theme=req.topics_or_theme,
            cta=req.cta,
            model=req.model,
        )
        return {"success": True, "pack": res}
    except Exception as exc:
        logger.exception("Social pack generation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ==============================================================================
# 9. CREATIVE LIBRARY ENDPOINTS
# ==============================================================================

@router.get("/library")
def api_list_library(
    workspace_id: int,
    asset_type: str | None = None,
    platform: str | None = None,
    search: str | None = None,
    favorite_only: bool = False,
    db: Session = Depends(get_db),
):
    _verify_workspace(db, workspace_id)
    q = db.query(CreativeAsset).filter(CreativeAsset.workspace_id == workspace_id)
    if asset_type:
        q = q.filter(CreativeAsset.asset_type == asset_type)
    if platform and platform != "all":
        q = q.filter(CreativeAsset.platform == platform)
    if favorite_only:
        q = q.filter(CreativeAsset.is_favorite == True)
    if search:
        s = f"%{search.strip()}%"
        q = q.filter((CreativeAsset.title.ilike(s)) | (CreativeAsset.tags.ilike(s)) | (CreativeAsset.brand_name.ilike(s)))

    items = q.order_by(CreativeAsset.updated_at.desc()).all()
    return {
        "assets": [
            {
                "id": a.id,
                "title": a.title,
                "brand_name": a.brand_name,
                "product_service": a.product_service,
                "asset_type": a.asset_type,
                "platform": a.platform,
                "campaign_name": a.campaign_name,
                "prompt": a.prompt,
                "content_text": a.content_text[:300] if a.content_text else "",
                "image_url": a.image_url,
                "thumbnail_url": a.thumbnail_url,
                "aspect_ratio": a.aspect_ratio,
                "visual_style": a.visual_style,
                "model_used": a.model_used,
                "status": a.status,
                "tags": a.tags,
                "is_favorite": a.is_favorite,
                "created_at": a.created_at.isoformat(),
            }
            for a in items
        ]
    }


@router.post("/library")
def api_save_library_asset(req: LibraryAssetSaveRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    asset = None
    if req.id:
        asset = db.query(CreativeAsset).filter(CreativeAsset.id == req.id, CreativeAsset.workspace_id == req.workspace_id).first()
    if not asset:
        asset = CreativeAsset(workspace_id=req.workspace_id, title=req.title, asset_type=req.asset_type)
        db.add(asset)

    asset.title = req.title
    asset.brand_name = req.brand_name
    asset.product_service = req.product_service
    asset.asset_type = req.asset_type
    asset.platform = req.platform
    asset.campaign_name = req.campaign_name
    asset.prompt = req.prompt
    asset.content_text = req.content_text
    asset.content_json = json.dumps(req.content_json)
    if req.image_url:
        asset.image_url = req.image_url
    if req.thumbnail_url:
        asset.thumbnail_url = req.thumbnail_url
    if req.image_path:
        asset.image_path = req.image_path
    asset.aspect_ratio = req.aspect_ratio
    asset.visual_style = req.visual_style
    asset.model_used = req.model_used
    asset.status = req.status
    asset.tags = req.tags
    asset.is_favorite = req.is_favorite

    db.commit()
    db.refresh(asset)
    return {"success": True, "id": asset.id, "message": "Saved to Creative Library."}


@router.put("/library/{asset_id}")
def api_update_library_asset(asset_id: int, updates: dict[str, Any], db: Session = Depends(get_db)):
    a = db.query(CreativeAsset).filter(CreativeAsset.id == asset_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found.")
    for k in ("title", "tags", "status", "is_favorite", "campaign_name", "content_text"):
        if k in updates:
            setattr(a, k, updates[k])
    db.commit()
    return {"success": True, "message": "Asset updated."}


@router.delete("/library/{asset_id}")
def api_delete_library_asset(asset_id: int, db: Session = Depends(get_db)):
    a = db.query(CreativeAsset).filter(CreativeAsset.id == asset_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found.")
    # Delete image file if present
    if a.image_path:
        try:
            p = Path(a.image_path)
            if p.exists():
                p.unlink(missing_ok=True)
        except Exception:
            pass
    db.delete(a)
    db.commit()
    return {"success": True, "message": "Asset deleted."}


# ==============================================================================
# 10. CONTENT CALENDAR ENDPOINTS
# ==============================================================================

@router.get("/calendar")
def api_list_calendar(workspace_id: int, start_date: str | None = None, end_date: str | None = None, db: Session = Depends(get_db)):
    _verify_workspace(db, workspace_id)
    q = db.query(ContentCalendarItem).filter(ContentCalendarItem.workspace_id == workspace_id)
    if start_date:
        q = q.filter(ContentCalendarItem.scheduled_date >= start_date)
    if end_date:
        q = q.filter(ContentCalendarItem.scheduled_date <= end_date)
    items = q.order_by(ContentCalendarItem.scheduled_date.asc(), ContentCalendarItem.time_slot.asc()).all()
    return {
        "items": [
            {
                "id": i.id,
                "title": i.title,
                "content_type": i.content_type,
                "platform": i.platform,
                "scheduled_date": i.scheduled_date,
                "time_slot": i.time_slot,
                "status": i.status,
                "campaign_name": i.campaign_name,
                "copy_text": i.copy_text,
                "image_asset_id": i.image_asset_id,
                "image_url": i.image_url,
                "notes": i.notes,
                "updated_at": i.updated_at.isoformat(),
            }
            for i in items
        ]
    }


@router.post("/calendar")
def api_save_calendar_item(req: CalendarItemSaveRequest, db: Session = Depends(get_db)):
    _verify_workspace(db, req.workspace_id)
    item = None
    if req.id:
        item = db.query(ContentCalendarItem).filter(ContentCalendarItem.id == req.id, ContentCalendarItem.workspace_id == req.workspace_id).first()
    if not item:
        item = ContentCalendarItem(workspace_id=req.workspace_id, title=req.title, scheduled_date=req.scheduled_date)
        db.add(item)

    item.title = req.title
    item.content_type = req.content_type
    item.platform = req.platform
    item.scheduled_date = req.scheduled_date
    item.time_slot = req.time_slot
    item.status = req.status
    item.campaign_name = req.campaign_name
    item.copy_text = req.copy_text
    item.image_asset_id = req.image_asset_id
    item.image_url = req.image_url
    item.notes = req.notes

    db.commit()
    db.refresh(item)
    return {"success": True, "id": item.id, "message": "Calendar item saved."}


@router.put("/calendar/{item_id}")
def api_update_calendar_item(item_id: int, updates: dict[str, Any], db: Session = Depends(get_db)):
    item = db.query(ContentCalendarItem).filter(ContentCalendarItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Calendar item not found.")
    for k in ("title", "scheduled_date", "time_slot", "status", "copy_text", "image_url", "image_asset_id", "notes", "platform"):
        if k in updates:
            setattr(item, k, updates[k])
    db.commit()
    return {"success": True, "message": "Calendar item updated."}


@router.delete("/calendar/{item_id}")
def api_delete_calendar_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(ContentCalendarItem).filter(ContentCalendarItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Calendar item not found.")
    db.delete(item)
    db.commit()
    return {"success": True, "message": "Calendar item deleted."}
