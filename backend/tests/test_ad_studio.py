from __future__ import annotations

import json
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import app
from app.models.models import Workspace


@pytest.fixture
def client_with_workspace(client):
    db = SessionLocal()
    ws = Workspace(name="Test Ad Studio Workspace", industry="E-commerce")
    db.add(ws)
    db.commit()
    db.refresh(ws)
    try:
        yield client, ws
    finally:
        db.close()


def test_ad_studio_models(client_with_workspace):
    client, ws = client_with_workspace
    resp = client.get("/api/ad-studio/models")
    assert resp.status_code == 200
    data = resp.json()
    assert "text_models" in data
    assert "image_models" in data
    assert "supported_aspect_ratios" in data
    assert len(data["supported_aspect_ratios"]) >= 5
    assert "visual_styles" in data
    assert "Photorealistic" in data["visual_styles"]


def test_content_studio_generate_and_transform(client_with_workspace):
    client, ws = client_with_workspace
    mock_content = {
        "title": "Boost Your Sales with Smart Marketing",
        "content": "Discover how automated marketing elevates your business results.",
        "hook": "Stop losing leads today.",
        "call_to_action": "Get started now",
        "hashtags": ["growth", "marketing"],
        "meta": {"tone_detected": "Professional"},
    }

    with patch("app.ai.creative_service._call_gemini_json", return_value=mock_content):
        resp = client.post(
            "/api/ad-studio/content/generate",
            json={
                "workspace_id": ws.id,
                "brand_name": "GrowthFlow",
                "product_service": "CRM Analytics",
                "content_type": "Social media post",
                "tone": "Professional",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["title"] == "Boost Your Sales with Smart Marketing"

    mock_transform = {
        "transformed_content": "Supercharge your business revenue in 3 easy steps.",
        "summary_of_changes": "Shortened and made punchier.",
    }
    with patch("app.ai.creative_service._call_gemini_json", return_value=mock_transform):
        resp = client.post(
            "/api/ad-studio/content/transform",
            json={
                "action": "shorten",
                "current_content": "Discover how automated marketing elevates your business results.",
            },
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["word_count"] > 0


def test_blog_generator_lifecycle(client_with_workspace):
    client, ws = client_with_workspace
    mock_blog = {
        "seo_title": "Top Marketing Automation Trends 2026",
        "alternative_headlines": ["Future of Marketing", "Automate or Perish"],
        "meta_description": "Comprehensive guide to 2026 marketing automation tools.",
        "slug": "marketing-automation-trends-2026",
        "primary_keyword": "marketing automation",
        "secondary_keywords": ["crm", "ai"],
        "search_intent": "Informational",
        "article_outline": [{"heading": "Introduction", "level": 2}],
        "introduction": "Marketing is shifting rapidly...",
        "complete_article": "# Top Marketing Automation Trends\n\nMarketing is evolving rapidly with AI tools.",
        "key_takeaways": ["AI saves time", "Data drives ROI"],
        "faq": [{"question": "What is automation?", "answer": "Using software to run marketing."}],
        "cta": "Contact us for a demo.",
        "suggested_internal_links": [],
        "featured_image_prompt": "Futuristic marketing dashboard",
        "social_captions": {"linkedin": "Check out these trends!"},
        "fact_checking_notes": "Verify market size stats",
    }

    with patch("app.ai.creative_service._call_gemini_json", return_value=mock_blog):
        resp = client.post(
            "/api/ad-studio/blog/generate",
            json={
                "workspace_id": ws.id,
                "topic": "Marketing Automation Trends",
                "brand_name": "MarketingFlow",
            },
        )
        assert resp.status_code == 200
        gen_data = resp.json()["data"]
        assert gen_data["seo_title"] == "Top Marketing Automation Trends 2026"

    # Save Blog
    save_resp = client.post(
        "/api/ad-studio/blog/save",
        json={
            "workspace_id": ws.id,
            "title": gen_data["seo_title"],
            "brand_name": "MarketingFlow",
            "topic": "Marketing Automation Trends",
            "seo_title": gen_data["seo_title"],
            "meta_description": gen_data["meta_description"],
            "slug": gen_data["slug"],
            "content_markdown": gen_data["complete_article"],
            "key_takeaways": gen_data["key_takeaways"],
            "faq": gen_data["faq"],
            "cta": gen_data["cta"],
        },
    )
    assert save_resp.status_code == 200
    blog_id = save_resp.json()["id"]

    # List Blogs
    list_resp = client.get(f"/api/ad-studio/blog?workspace_id={ws.id}")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["blogs"]) >= 1

    # Get Single Blog
    get_resp = client.get(f"/api/ad-studio/blog/{blog_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["title"] == "Top Marketing Automation Trends 2026"

    # Export Blog
    exp_md = client.get(f"/api/ad-studio/blog/{blog_id}/export?format=markdown")
    assert exp_md.status_code == 200
    assert "Top Marketing Automation Trends" in exp_md.text

    exp_html = client.get(f"/api/ad-studio/blog/{blog_id}/export?format=html")
    assert exp_html.status_code == 200
    assert "<html" in exp_html.text.lower()


def test_ad_copy_and_ab_testing(client_with_workspace):
    client, ws = client_with_workspace
    mock_ad_copy = {
        "platform": "google_ads",
        "headlines": ["AI Marketing Tool", "Scale Revenue Today", "Automate Campaigns"],
        "descriptions": ["Discover how AI eliminates manual reporting and drives 3x higher conversion."],
        "keywords": ["ai marketing", "growth software"],
    }
    with patch("app.ai.creative_service._call_gemini_json", return_value=mock_ad_copy):
        resp = client.post(
            "/api/ad-studio/ad-copy/generate",
            json={
                "workspace_id": ws.id,
                "brand_name": "AdFlow",
                "product_service": "Smart Ad Manager",
                "platform": "google_ads",
            },
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert all(len(h) <= 30 for h in data["headlines"])

    mock_ab = {
        "platform": "Meta Ads",
        "variations": [
            {"version": "A", "angle": "Emotional", "hook": "Feel confident", "headline": "Peace of mind"},
            {"version": "B", "angle": "Benefit-Focused", "hook": "Save 10 hrs", "headline": "10x Productivity"},
        ],
    }
    with patch("app.ai.creative_service._call_gemini_json", return_value=mock_ab):
        ab_resp = client.post(
            "/api/ad-studio/ad-copy/ab-testing",
            json={
                "workspace_id": ws.id,
                "brand_name": "AdFlow",
                "product_service": "Smart Ad Manager",
            },
        )
        assert ab_resp.status_code == 200
        assert len(ab_resp.json()["data"]["variations"]) >= 2


def test_campaign_in_a_click_lifecycle(client_with_workspace):
    client, ws = client_with_workspace
    mock_pkg = {
        "campaign_name": "Summer Growth Blast",
        "campaign_objective": "Lead Generation",
        "target_audience": "Tech founders",
        "customer_pain_points": ["High acquisition cost"],
        "value_proposition": "Cut acquisition costs in half.",
        "campaign_concept": "Empowering lean startups",
        "core_messaging": "Smarter growth, zero waste.",
        "headlines": ["Scale Without The Fluff"],
        "ad_copy_variations": [{"platform": "Meta Ads", "headline": "Scale Now", "body": "Try today."}],
        "social_posts": [{"platform": "Instagram", "hook": "Here is how to win", "caption": "Details inside"}],
        "blog_article_draft": {"title": "Lean Growth Guide", "outline": []},
        "email_draft": {"subject_lines": ["Quick question about your ads"], "body_text": "Hey there..."},
        "image_creative_prompts": [{"concept_name": "Hero", "prompt": "Founders looking at growth chart"}],
        "cta_variations": ["Start Now"],
        "content_schedule_recommendation": [{"week": 1, "theme": "Launch"}],
        "ab_testing_strategy": "Test A vs B",
        "kpis_to_monitor": ["CTR", "CPA"],
    }
    with patch("app.ai.creative_service._call_gemini_json", return_value=mock_pkg):
        resp = client.post(
            "/api/ad-studio/campaign/generate",
            json={
                "workspace_id": ws.id,
                "brand_name": "GrowthEngine",
                "product_service": "B2B SaaS",
                "campaign_objective": "Lead Generation",
                "target_audience": "Tech founders",
            },
        )
        assert resp.status_code == 200
        camp = resp.json()["campaign"]
        assert camp["campaign_name"] == "Summer Growth Blast"

    save_resp = client.post(
        "/api/ad-studio/campaign/save",
        json={
            "workspace_id": ws.id,
            "campaign_name": camp["campaign_name"],
            "brand_name": "GrowthEngine",
            "product_service": "B2B SaaS",
            "strategy": {"concept": camp["campaign_concept"]},
            "headlines": camp["headlines"],
            "ad_copy": camp["ad_copy_variations"],
        },
    )
    assert save_resp.status_code == 200
    cid = save_resp.json()["id"]

    list_resp = client.get(f"/api/ad-studio/campaigns?workspace_id={ws.id}")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["campaigns"]) >= 1

    del_resp = client.delete(f"/api/ad-studio/campaigns/{cid}")
    assert del_resp.status_code == 200


def test_creative_library_and_calendar(client_with_workspace):
    client, ws = client_with_workspace
    # Save to Creative Library
    save_lib = client.post(
        "/api/ad-studio/library",
        json={
            "workspace_id": ws.id,
            "title": "Summer Campaign Hero Poster",
            "asset_type": "ad_copy",
            "platform": "meta",
            "content_text": "High converting ad text copy",
            "tags": "summer, promo",
        },
    )
    assert save_lib.status_code == 200
    asset_id = save_lib.json()["id"]

    # List Library
    lib_resp = client.get(f"/api/ad-studio/library?workspace_id={ws.id}")
    assert lib_resp.status_code == 200
    assert len(lib_resp.json()["assets"]) >= 1

    # Calendar Item
    cal_save = client.post(
        "/api/ad-studio/calendar",
        json={
            "workspace_id": ws.id,
            "title": "Instagram Carousel Launch",
            "content_type": "instagram",
            "scheduled_date": "2026-12-05",
            "time_slot": "14:00",
            "copy_text": "Here are 5 tips for holiday marketing...",
            "image_asset_id": asset_id,
        },
    )
    assert cal_save.status_code == 200
    cal_id = cal_save.json()["id"]

    cal_list = client.get(f"/api/ad-studio/calendar?workspace_id={ws.id}")
    assert cal_list.status_code == 200
    assert len(cal_list.json()["items"]) >= 1

    # Delete Calendar Item
    del_cal = client.delete(f"/api/ad-studio/calendar/{cal_id}")
    assert del_cal.status_code == 200


def test_cloudflare_image_settings_and_generation(client_with_workspace):
    import base64
    import io
    from PIL import Image as PILImage

    client, ws = client_with_workspace

    # 1. Configure Cloudflare token + Account ID via Settings API
    upd = client.put(
        "/api/settings/image-ai",
        json={
            "cloudflare_api_token": "cfut_test_dummy_token_1234567890",
            "cloudflare_account_id": "0123456789abcdef0123456789abcdef",
            "default_image_model": "@cf/black-forest-labs/flux-1-schnell",
        },
    )
    assert upd.status_code == 200
    cfg = upd.json()
    assert cfg["token_configured"] is True
    assert cfg["account_id_configured"] is True
    assert "cfut_test_dummy_token_1234567890" not in json.dumps(cfg)
    assert "0123456789abcdef0123456789abcdef" not in json.dumps(cfg)

    # 2. Verify /api/ad-studio/models reports Cloudflare default
    models_resp = client.get("/api/ad-studio/models")
    assert models_resp.status_code == 200
    mdata = models_resp.json()
    assert mdata["cloudflare_configured"] is True
    assert mdata["cloudflare_account_id_configured"] is True
    assert mdata["default_image_model"] == "@cf/black-forest-labs/flux-1-schnell"

    # 3. Create synthetic PNG bytes for mocking Cloudflare response
    buf = io.BytesIO()
    PILImage.new("RGB", (64, 64), color=(79, 70, 229)).save(buf, format="PNG")
    png_bytes = buf.getvalue()
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "application/json"}
    mock_resp.json.return_value = {"success": True, "result": {"image": b64_png}}

    mock_http_client = MagicMock()
    mock_http_client.__enter__.return_value = mock_http_client
    mock_http_client.__exit__.return_value = None
    mock_http_client.post.return_value = mock_resp

    with patch("app.ai.cloudflare_ai.httpx.Client", return_value=mock_http_client):
        gen_resp = client.post(
            "/api/ad-studio/images/generate",
            json={
                "workspace_id": ws.id,
                "prompt": "Luxury smartwatch on obsidian stone",
                "brand_name": "ChronoTech",
                "aspect_ratio": "16:9",
                "number_of_images": 1,
                "model": "@cf/black-forest-labs/flux-1-schnell",
            },
        )
    assert gen_resp.status_code == 200
    posted_call = mock_http_client.post.call_args
    posted_json = posted_call.kwargs["json"]
    assert "seed" not in posted_json
    assert set(posted_json.keys()) == {"prompt", "steps"}
    imgs = gen_resp.json()["images"]
    assert len(imgs) == 1
    assert imgs[0]["model_used"] == "@cf/black-forest-labs/flux-1-schnell"

    # 4. Verify generated image file can be fetched
    file_resp = client.get(imgs[0]["image_url"])
    assert file_resp.status_code == 200
    assert file_resp.headers["content-type"].startswith("image/")

    # 5. Test Cloudflare img2img edit
    mock_edit_resp = MagicMock()
    mock_edit_resp.status_code = 200
    mock_edit_resp.content = png_bytes
    with patch("app.ai.cloudflare_ai.httpx.post", return_value=mock_edit_resp):
        edit_resp = client.post(
            "/api/ad-studio/images/edit",
            json={
                "workspace_id": ws.id,
                "source_asset_id": imgs[0]["id"],
                "edit_instructions": "Add warm golden sunset rim light",
                "model": "@cf/black-forest-labs/flux-1-schnell",
            },
        )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["image"]["parent_asset_id"] == imgs[0]["id"]

    # Clean up test token override from encrypted store
    client.post("/api/settings/image-ai/clear")
