from __future__ import annotations

import json
import logging
import re
from typing import Any
from google import genai
from google.genai import types

from app.ai.error_handler import AIProviderError, classify_ai_error
from app.ai.key_manager import get_effective_api_key

logger = logging.getLogger("marketingflow.creative_service")

DEFAULT_TEXT_MODEL = "gemini-2.5-flash"


def _call_gemini_json(system_prompt: str, user_prompt: str, model: str = DEFAULT_TEXT_MODEL) -> dict[str, Any]:
    api_key, _ = get_effective_api_key("google_ai_studio")
    if not api_key:
        raise AIProviderError(
            "missing_key",
            "Google AI Studio API key is not configured.",
            action_hint="Configure your Gemini API key in Settings -> AI Configuration.",
        )

    chosen_model = (model or DEFAULT_TEXT_MODEL).strip()
    try:
        client = genai.Client(api_key=api_key)
        cfg = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.3,
            response_mime_type="application/json",
        )
        res = client.models.generate_content(
            model=chosen_model,
            contents=user_prompt,
            config=cfg,
        )
        text = (res.text or "").strip()
        cleaned = text.strip("`").strip()
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
        return json.loads(cleaned)
    except Exception as exc:
        logger.exception("Gemini JSON call failed with model %s", chosen_model)
        raise classify_ai_error(exc, provider="google_ai_studio", model=chosen_model)


def _call_gemini_text(system_prompt: str, user_prompt: str, model: str = DEFAULT_TEXT_MODEL) -> str:
    api_key, _ = get_effective_api_key("google_ai_studio")
    if not api_key:
        raise AIProviderError(
            "missing_key",
            "Google AI Studio API key is not configured.",
            action_hint="Configure your Gemini API key in Settings -> AI Configuration.",
        )

    chosen_model = (model or DEFAULT_TEXT_MODEL).strip()
    try:
        client = genai.Client(api_key=api_key)
        cfg = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.4,
        )
        res = client.models.generate_content(
            model=chosen_model,
            contents=user_prompt,
            config=cfg,
        )
        return (res.text or "").strip()
    except Exception as exc:
        logger.exception("Gemini text call failed with model %s", chosen_model)
        raise classify_ai_error(exc, provider="google_ai_studio", model=chosen_model)


# ==============================================================================
# 1. CONTENT STUDIO
# ==============================================================================

def generate_content_studio_item(
    brand_name: str,
    product_service: str,
    target_audience: str,
    industry: str,
    campaign_objective: str,
    platform: str,
    content_type: str,
    tone: str = "Professional",
    keywords: str = "",
    language: str = "English",
    cta: str = "",
    additional_instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an elite marketing copywriter and creative director. "
        "Generate high-performing, conversion-oriented marketing content strictly adhering to the requested format, tone, and platform. "
        "Return a valid JSON object matching the requested schema. Never invent unverifiable claims or fake customer testimonials."
    )
    user_prompt = f"""
Generate marketing content with the following specifications:
- Brand Name: {brand_name or 'Our Brand'}
- Product/Service: {product_service or 'Marketing Solutions'}
- Target Audience: {target_audience or 'General Customers'}
- Industry: {industry or 'General'}
- Campaign Objective: {campaign_objective or 'Brand Awareness'}
- Platform: {platform or 'Universal'}
- Content Type: {content_type or 'Social media post'}
- Tone: {tone or 'Professional'}
- Target Keywords: {keywords}
- Language: {language or 'English'}
- Desired Call-to-Action (CTA): {cta}
- Additional Guidelines: {additional_instructions}

Return JSON with this exact structure:
{{
  "title": "Creative headline / working title",
  "content": "Full formatted content body ready for publish or use (in clean Markdown)",
  "hook": "Compelling first line or opening hook",
  "call_to_action": "Primary CTA statement",
  "hashtags": ["hashtag1", "hashtag2"],
  "meta": {{
    "word_count": 0,
    "character_count": 0,
    "reading_time_seconds": 0,
    "tone_detected": "{tone}",
    "platform_recommendations": "Specific tactical advice for posting on {platform}"
  }}
}}
"""
    data = _call_gemini_json(system_prompt, user_prompt, model=model)
    body = str(data.get("content", ""))
    words = len(body.split())
    chars = len(body)
    data.setdefault("meta", {})
    data["meta"]["word_count"] = words
    data["meta"]["character_count"] = chars
    data["meta"]["reading_time_seconds"] = max(10, int(words / 3.5))
    return data


def transform_content_action(
    action: str,  # rewrite, shorten, expand, change_tone, translate, improve_seo
    current_content: str,
    target_param: str = "",  # new tone, new language, or focus keyword
    instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an expert marketing editor. Refine or transform the provided marketing text according to the specific action. "
        "Preserve brand essence, improve clarity, and eliminate fluff. Return valid JSON."
    )
    user_prompt = f"""
Current Content:
\"\"\"{current_content}\"\"\"

Action Requested: {action}
Target Parameter (Tone/Language/Keyword if applicable): {target_param}
Additional Guidance: {instructions}

Return JSON with:
{{
  "transformed_content": "The refined, rewritten, or transformed content",
  "summary_of_changes": "Brief bulleted or sentence explanation of what was improved",
  "word_count": 0,
  "character_count": 0
}}
"""
    data = _call_gemini_json(system_prompt, user_prompt, model=model)
    body = str(data.get("transformed_content", ""))
    data["word_count"] = len(body.split())
    data["character_count"] = len(body)
    return data


# ==============================================================================
# 2. BLOG GENERATOR
# ==============================================================================

def generate_full_blog(
    topic: str,
    blog_title: str = "",
    brand_name: str = "",
    industry: str = "",
    target_audience: str = "",
    primary_keyword: str = "",
    secondary_keywords: list[str] | str = "",
    search_intent: str = "Informational",
    blog_length: str = "medium",  # short (600w), medium (1200w), long (2000w)
    tone: str = "Professional",
    language: str = "English",
    article_type: str = "SEO blog",
    cta: str = "",
    reference_url: str = "",
    additional_context: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an award-winning SEO content strategist, journalist, and senior blog writer. "
        "Generate comprehensive, highly engaging, organically rankable blog articles. "
        "Adhere to strict editorial integrity: Never fabricate statistics, citations, or case studies. "
        "Explicitly flag any industry claims or statistical placeholders that require fact-checking. "
        "Format the complete article in clean GitHub-Flavored Markdown with crisp H1, H2, and H3 headers. "
        "Return valid JSON matching the exact schema."
    )

    length_target = {
        "short": "approximately 600-800 words",
        "medium": "approximately 1200-1500 words with thorough exploration",
        "long": "comprehensive long-form guide 1800-2400 words with detailed actionable sections",
    }.get(blog_length.lower(), "approximately 1200-1500 words")

    sec_kw_str = ", ".join(secondary_keywords) if isinstance(secondary_keywords, list) else str(secondary_keywords)

    user_prompt = f"""
Write a complete {article_type} blog article with the following requirements:
- Topic: {topic}
- Suggested Title: {blog_title or topic}
- Brand/Business Name: {brand_name or 'Our Brand'}
- Industry: {industry or 'General Industry'}
- Target Audience: {target_audience or 'Target Professionals and Consumers'}
- Primary Keyword: {primary_keyword or topic}
- Secondary Keywords: {sec_kw_str}
- Search Intent: {search_intent}
- Length Target: {length_target}
- Tone: {tone}
- Language: {language}
- Call to Action (CTA): {cta}
- Reference URL / Source Context: {reference_url}
- Extra Context: {additional_context}

Return a JSON object with this exact structure:
{{
  "seo_title": "Optimized title under 60 characters with primary keyword",
  "alternative_headlines": ["Headline 2", "Headline 3", "Headline 4"],
  "meta_description": "Click-worthy meta description under 155 characters",
  "slug": "url-friendly-slug-with-primary-keyword",
  "primary_keyword": "{primary_keyword or topic}",
  "secondary_keywords": ["kw1", "kw2", "kw3"],
  "search_intent": "{search_intent}",
  "article_outline": [
    {{"heading": "H1/H2 Title", "level": 2, "summary": "Section goal"}},
    {{"heading": "Subheading", "level": 3, "summary": "Subsection details"}}
  ],
  "introduction": "Engaging introduction with hook, problem framing, and preview",
  "complete_article": "Complete formatted article in Markdown with H1, H2, H3 tags, lists, bold highlights, introduction, body, and conclusion",
  "key_takeaways": ["Takeaway 1", "Takeaway 2", "Takeaway 3", "Takeaway 4"],
  "faq": [
    {{"question": "Frequent question 1?", "answer": "Clear concise answer."}},
    {{"question": "Frequent question 2?", "answer": "Clear concise answer."}},
    {{"question": "Frequent question 3?", "answer": "Clear concise answer."}}
  ],
  "cta": "{cta or 'Explore our comprehensive solutions today.'}",
  "suggested_internal_links": [
    {{"anchor_text": "keyword anchor", "recommended_topic": "related topic to link"}}
  ],
  "featured_image_prompt": "Detailed AI image generation prompt for a photorealistic or illustrative blog banner",
  "social_captions": {{
    "linkedin": "Engaging professional caption with hashtags",
    "x_twitter": "Punchy tweet under 280 characters with hashtags",
    "instagram": "Visual caption with hook and relevant hashtags"
  }},
  "fact_checking_notes": "List any specific data points, quotes, or claims that editorial staff should double-check against official documentation."
}}
"""
    data = _call_gemini_json(system_prompt, user_prompt, model=model)
    article_text = str(data.get("complete_article", ""))
    words = len(article_text.split())
    data["word_count"] = words
    data["reading_time_minutes"] = max(1, round(words / 220))
    return data


def regenerate_blog_section(
    section_name: str,  # "outline", "introduction", "section", "faq", "key_takeaways", "meta", "cta"
    blog_context: dict[str, Any],
    specific_heading: str = "",
    instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an expert editorial writer. Regenerate only the requested blog section while keeping perfect thematic harmony "
        "with the overall blog article. Do not invent unverifiable statistics. Return valid JSON."
    )
    user_prompt = f"""
Blog Topic: {blog_context.get('topic', '')}
Primary Keyword: {blog_context.get('primary_keyword', '')}
Current Title: {blog_context.get('seo_title', '')}
Target Audience: {blog_context.get('target_audience', '')}
Section to Regenerate: {section_name}
Target Heading (if applicable): {specific_heading}
Specific Editorial Instructions: {instructions}

Return JSON with:
{{
  "section_name": "{section_name}",
  "regenerated_content": "The newly generated section content (formatted in Markdown or structured text)",
  "data": {{}}
}}
"""
    return _call_gemini_json(system_prompt, user_prompt, model=model)


# ==============================================================================
# 3. AI AD COPY GENERATOR & A/B TESTING
# ==============================================================================

def generate_platform_ad_copy(
    brand_name: str,
    product_service: str,
    product_benefits: str,
    target_audience: str,
    platform: str,  # meta, google_ads, linkedin, instagram, youtube
    campaign_objective: str = "Conversions",
    offer: str = "",
    price: str = "",
    cta: str = "Learn More",
    tone: str = "Persuasive",
    character_limit: int = 0,
    keywords: str = "",
    competitor_positioning: str = "",
    additional_instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an elite paid media copywriter specializing in Meta Ads, Google Ads, LinkedIn Ads, Instagram, and YouTube. "
        "You strictly adhere to character limit constraints: Google Ads headlines must NOT exceed 30 characters each; descriptions must NOT exceed 90 characters each. "
        "Never invent fake customer testimonials. Return valid JSON matching the requested platform format."
    )

    platform_rules = {
        "google_ads": "Generate 5 responsive search headlines (each max 30 characters, validate length) and 4 descriptions (each max 90 characters, validate length), plus 10 relevant search keywords and CTA.",
        "meta": "Generate 3 primary text options (short, medium, storytelling), 3 punchy headlines, 2 descriptions, and CTA recommendation.",
        "linkedin": "Generate professional B2B ad copy targeting decision-makers: primary text, headline, description, CTA, and target angle.",
        "instagram": "Generate 2 Instagram captions (one punchy short-form, one engaging story-driven), hook line, CTA, and 15 curated hashtags.",
        "youtube": "Generate video title under 70 chars, description box copy, 5-second video opening hook, video CTA, and 3 thumbnail text badge ideas.",
    }.get(platform.lower(), "Generate comprehensive high-converting ad copy with headline, primary text, description, and CTA.")

    user_prompt = f"""
Create advertising copy for:
- Platform: {platform}
- Brand Name: {brand_name}
- Product/Service: {product_service}
- Key Benefits: {product_benefits}
- Target Audience: {target_audience}
- Campaign Objective: {campaign_objective}
- Offer/Promo: {offer}
- Price Point: {price}
- CTA: {cta}
- Tone: {tone}
- Keywords: {keywords}
- Competitor Positioning: {competitor_positioning}
- Custom Instructions: {additional_instructions}

Platform Specific Directives:
{platform_rules}

Return JSON with this exact schema:
{{
  "platform": "{platform}",
  "headlines": ["Headline 1", "Headline 2", "Headline 3"],
  "primary_texts": ["Primary copy variant 1", "Primary copy variant 2"],
  "descriptions": ["Description 1", "Description 2"],
  "call_to_action": "{cta}",
  "keywords": ["keyword 1", "keyword 2"],
  "hooks": ["Hook option 1", "Hook option 2"],
  "hashtags": ["hashtag1", "hashtag2"],
  "thumbnail_texts": ["Thumbnail text 1", "Thumbnail text 2"],
  "character_counts": {{
    "headlines": [15, 22, 28],
    "descriptions": [65, 82]
  }},
  "ad_recommendations": "Tactical advice for targeting and budget allocation on {platform}"
}}
"""
    data = _call_gemini_json(system_prompt, user_prompt, model=model)
    # Validate Google character limits if Google Ads
    if platform.lower() == "google_ads":
        valid_h = [h[:30] for h in data.get("headlines", [])]
        valid_d = [d[:90] for d in data.get("descriptions", [])]
        data["headlines"] = valid_h
        data["descriptions"] = valid_d
        data["character_counts"] = {
            "headlines": [len(h) for h in valid_h],
            "descriptions": [len(d) for d in valid_d],
        }
    return data


def generate_ab_testing_variations(
    brand_name: str,
    product_service: str,
    product_benefits: str,
    target_audience: str,
    platform: str = "Meta Ads",
    offer: str = "",
    cta: str = "Get Started",
    additional_instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    """Generate 5 distinct angle variations (A through E) for rigorous A/B split testing."""
    system_prompt = (
        "You are an expert growth marketing experimentation lead. "
        "Generate 5 distinct, psychologically compelling ad copy variations for an A/B split test: "
        "Version A: Emotional connection & empathy "
        "Version B: Benefit-focused & ROI driven "
        "Version C: Problem-solving & pain point relief "
        "Version D: Urgency & scarcity focused "
        "Version E: Social-proof & credibility focused (without fake testimonials). "
        "Return valid JSON."
    )
    user_prompt = f"""
Generate an A/B Testing Copy Suite for:
- Brand: {brand_name}
- Product: {product_service}
- Key Benefits: {product_benefits}
- Target Audience: {target_audience}
- Platform: {platform}
- Offer: {offer}
- CTA: {cta}
- Guidance: {additional_instructions}

Return JSON with this exact structure:
{{
  "platform": "{platform}",
  "variations": [
    {{
      "version": "A",
      "angle": "Emotional",
      "hook": "Emotional opening hook",
      "headline": "Emotional headline",
      "body": "Empathetic ad text connecting with the user's aspirations",
      "cta": "{cta}",
      "target_psychology": "Appeals to pride, security, and personal relief"
    }},
    {{
      "version": "B",
      "angle": "Benefit-Focused",
      "hook": "Clear value hook",
      "headline": "Benefit-first headline",
      "body": "Direct explanation of tangible performance or time-saving benefits",
      "cta": "{cta}",
      "target_psychology": "Appeals to efficiency, ROI, and measurable gain"
    }},
    {{
      "version": "C",
      "angle": "Problem-Solving",
      "hook": "Pain point agitation",
      "headline": "Solution-oriented headline",
      "body": "Frames the customer's top frustration and presents the immediate fix",
      "cta": "{cta}",
      "target_psychology": "Relieves acute friction and wasted effort"
    }},
    {{
      "version": "D",
      "angle": "Urgency-Focused",
      "hook": "Time-sensitive hook",
      "headline": "Urgent headline",
      "body": "Highlights prompt action, limited availability, or immediate seasonal readiness",
      "cta": "{cta}",
      "target_psychology": "Loss aversion and fear of falling behind"
    }},
    {{
      "version": "E",
      "angle": "Social-Proof Focused",
      "hook": "Category credibility hook",
      "headline": "Validation headline",
      "body": "Highlights market adoption, industry benchmarks, and proven methodology without inventing fake quotes",
      "cta": "{cta}",
      "target_psychology": "Safety in numbers and validated industry trust"
    }}
  ],
  "testing_recommendation": "Guidance on how to split traffic, sample sizes needed, and primary conversion metrics."
}}
"""
    return _call_gemini_json(system_prompt, user_prompt, model=model)


# ==============================================================================
# 4. CAMPAIGN-IN-A-CLICK
# ==============================================================================

def generate_complete_campaign_package(
    brand_name: str,
    product_service: str,
    campaign_objective: str,
    target_audience: str,
    duration: str = "30 days",
    budget: str = "",
    offer: str = "",
    platform: str = "cross-platform",
    tone: str = "Professional",
    market_location: str = "Global",
    additional_instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an executive marketing director and creative strategist. "
        "Design a 360-degree, holistic marketing campaign package. "
        "Generate concrete, deployable assets across strategy, ad copy, organic social, blog, email, visual prompts, and calendar. "
        "Do not invent fake customer testimonials. Return valid JSON."
    )
    user_prompt = f"""
Design a complete marketing campaign package for:
- Brand Name: {brand_name}
- Product/Service: {product_service}
- Campaign Objective: {campaign_objective}
- Target Audience: {target_audience}
- Campaign Duration: {duration}
- Estimated Budget: {budget or 'Flexible'}
- Special Offer: {offer or 'Standard Offer'}
- Primary Platform / Scope: {platform}
- Tone of Voice: {tone}
- Target Location / Market: {market_location}
- Extra Notes: {additional_instructions}

Return JSON with this exact comprehensive structure:
{{
  "campaign_name": "Punchy memorable campaign name",
  "campaign_objective": "{campaign_objective}",
  "target_audience": "{target_audience}",
  "customer_pain_points": [
    "Pain point 1 description",
    "Pain point 2 description",
    "Pain point 3 description"
  ],
  "value_proposition": "Clear compelling one-sentence value proposition",
  "campaign_concept": "The central creative idea and thematic narrative",
  "core_messaging": "Key brand message to repeat across all touchpoints",
  "headlines": [
    "Headline 1",
    "Headline 2",
    "Headline 3",
    "Headline 4"
  ],
  "ad_copy_variations": [
    {{"platform": "Meta Ads", "headline": "Headline", "body": "Copy", "cta": "Learn More"}},
    {{"platform": "Google Ads", "headline": "Headline", "body": "Copy", "cta": "Shop Now"}},
    {{"platform": "LinkedIn Ads", "headline": "Headline", "body": "Copy", "cta": "Request Demo"}}
  ],
  "social_posts": [
    {{"platform": "Instagram", "hook": "Hook", "caption": "Caption with hashtags", "cta": "Link in bio"}},
    {{"platform": "LinkedIn", "hook": "Hook", "caption": "Thoughtful post", "cta": "Comment below"}},
    {{"platform": "X (Twitter)", "hook": "Hook", "caption": "Short punchy tweet", "cta": "RT & Follow"}}
  ],
  "blog_article_draft": {{
    "title": "Supporting SEO Blog Title",
    "outline": ["Intro", "Section 1", "Section 2", "Conclusion"],
    "summary": "Brief 150-word synopsis of the blog article"
  }},
  "email_marketing_draft": {{
    "subject_lines": ["Subject 1 (Curiosity)", "Subject 2 (Benefit)", "Subject 3 (Urgency)"],
    "preview_text": "Engaging preheader snippet",
    "body_text": "High-converting email copy with greeting, pain point, solution, and CTA button text",
    "cta_button": "Claim Your Offer"
  }},
  "image_creative_prompts": [
    {{"concept_name": "Hero Concept", "prompt": "Detailed AI image generation prompt for main visual", "aspect_ratio": "1:1"}},
    {{"concept_name": "Lifestyle Visual", "prompt": "Detailed AI image prompt showing user benefit", "aspect_ratio": "16:9"}},
    {{"concept_name": "Story Banner", "prompt": "Detailed AI prompt for vertical story ad", "aspect_ratio": "9:16"}}
  ],
  "cta_variations": ["Explore Now", "Start Free Trial", "Book Strategy Call", "Upgrade Today"],
  "content_schedule_recommendation": [
    {{"week": 1, "theme": "Awareness & Problem Identification", "actions": "Launch Meta ads, publish hero blog, post 3x social"}},
    {{"week": 2, "theme": "Solution Education & Deep Dive", "actions": "Send newsletter, release carousel breakdown, Google Search ads"}},
    {{"week": 3, "theme": "Social Proof & Overcoming Objections", "actions": "Customer case study spotlight, live Q&A teaser, retargeting ads"}},
    {{"week": 4, "theme": "Conversion Push & Offer Close", "actions": "Urgency email, final promotion reminder, limited-time CTA"}}
  ],
  "ab_testing_strategy": "Guidance on testing Emotional vs. Benefit ad creative and testing subject lines.",
  "kpis_to_monitor": ["Click-Through Rate (CTR)", "Cost Per Acquisition (CPA)", "Email Open & Click Rate", "Landing Page Conversion Rate"]
}}
"""
    return _call_gemini_json(system_prompt, user_prompt, model=model)


def regenerate_campaign_element(
    element_type: str,  # "strategy", "blog", "ad_copy", "social_posts", "email", "image_prompts"
    campaign_context: dict[str, Any],
    instructions: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an executive creative director. Regenerate only the specified campaign component "
        "while keeping full alignment with the overall campaign objectives. Return valid JSON."
    )
    user_prompt = f"""
Campaign: {campaign_context.get('campaign_name', '')}
Brand: {campaign_context.get('brand_name', '')}
Product: {campaign_context.get('product_service', '')}
Objective: {campaign_context.get('campaign_objective', '')}
Target Audience: {campaign_context.get('target_audience', '')}
Element to Regenerate: {element_type}
Specific Adjustments: {instructions}

Return JSON with:
{{
  "element_type": "{element_type}",
  "data": {{}}
}}
"""
    return _call_gemini_json(system_prompt, user_prompt, model=model)


# ==============================================================================
# 5. SOCIAL MEDIA CONTENT GENERATOR
# ==============================================================================

def generate_social_media_pack(
    brand_name: str,
    product_service: str,
    target_audience: str,
    platforms: list[str],
    pack_type: str = "weekly",  # weekly (5-7 posts), monthly (15-20 posts), single
    objective: str = "Engagement",
    tone: str = "Conversational",
    topics_or_theme: str = "",
    cta: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are a top-tier social media manager and content creator. "
        "Generate multi-platform, high-engagement social media posts complete with hooks, captions, hashtags, "
        "carousel slide outlines, reel/short video scripts, and image prompts. "
        "Return valid JSON."
    )
    plat_str = ", ".join(platforms) if platforms else "Instagram, LinkedIn, X, Facebook"
    count = 5 if pack_type == "weekly" else (15 if pack_type == "monthly" else 3)

    user_prompt = f"""
Generate a social media content pack:
- Brand: {brand_name}
- Product: {product_service}
- Target Audience: {target_audience}
- Platforms: {plat_str}
- Pack Scope: {pack_type} ({count} diverse posts)
- Primary Objective: {objective}
- Tone: {tone}
- Theme/Topics: {topics_or_theme or 'Industry insights, practical tips, and product spotlight'}
- CTA: {cta}

Return JSON with this schema:
{{
  "theme": "{topics_or_theme or 'Weekly Engagement'}",
  "posts": [
    {{
      "day_number": 1,
      "platform": "Instagram",
      "format": "Carousel (5 Slides)",
      "hook": "Slide 1 Hook text",
      "caption": "Full Instagram caption with CTA",
      "hashtags": ["tag1", "tag2"],
      "carousel_slides": [
        {{"slide": 1, "headline": "Headline", "text": "Body"}},
        {{"slide": 2, "headline": "Headline", "text": "Body"}},
        {{"slide": 3, "headline": "Headline", "text": "Body"}},
        {{"slide": 4, "headline": "Headline", "text": "Body"}},
        {{"slide": 5, "headline": "CTA", "text": "Follow for more"}}
      ],
      "visual_prompt": "Image prompt for visual asset"
    }},
    {{
      "day_number": 2,
      "platform": "LinkedIn",
      "format": "Thought Leadership Post",
      "hook": "Contrarian opening line",
      "caption": "Insightful professional story post with bullet points and discussion question",
      "hashtags": ["b2b", "leadership"],
      "visual_prompt": "Clean infographic or executive desk photo prompt"
    }},
    {{
      "day_number": 3,
      "platform": "YouTube / Instagram Reel",
      "format": "Short-Form Video (30s)",
      "hook": "0-3s visual and verbal hook",
      "caption": "Short video description",
      "hashtags": ["reels", "shorts"],
      "script": "0-5s: Hook\\n5-20s: 3 Core Tips\\n20-30s: Strong CTA",
      "visual_prompt": "Thumbnail concept"
    }}
  ]
}}
"""
    return _call_gemini_json(system_prompt, user_prompt, model=model)


# ==============================================================================
# 6. AD CREATIVE CONCEPT GENERATOR (FOR OVERLAY CANVAS)
# ==============================================================================

def generate_ad_creative_concept(
    creative_type: str,  # product_ad, promo_poster, sale_banner, brand_awareness, festival, new_launch, lead_gen, event
    brand_name: str,
    product_service: str,
    offer: str = "",
    target_audience: str = "",
    platform_format: str = "Instagram Square (1:1)",
    brand_colors: str = "",
    additional_notes: str = "",
    model: str = DEFAULT_TEXT_MODEL,
) -> dict[str, Any]:
    system_prompt = (
        "You are an art director and visual designer. "
        "Generate a complete advertising design concept with copy, visual direction, layout presets, and an AI image prompt. "
        "The copy will be rendered as editable text overlays on the frontend canvas over the background image. "
        "Return valid JSON."
    )
    user_prompt = f"""
Creative Type: {creative_type}
Brand Name: {brand_name}
Product/Service: {product_service}
Special Offer/Price: {offer}
Target Audience: {target_audience}
Format: {platform_format}
Brand Colors Preferred: {brand_colors or 'Complementary high-contrast palette'}
Notes: {additional_notes}

Return JSON with:
{{
  "headline": "Bold high-impact main headline (under 8 words)",
  "subheadline": "Supporting value statement (under 15 words)",
  "cta_text": "Action button text like 'Get 40% Off' or 'Shop New Arrivals'",
  "badge_text": "e.g. 'LIMITED TIME OFFER' or 'NEW ARRIVAL'",
  "visual_direction": "Art director note explaining the layout, negative space, and model/product placement",
  "suggested_colors": {{
    "background_tint": "#1E1B4B",
    "headline_color": "#FFFFFF",
    "subheadline_color": "#E0E7FF",
    "cta_bg": "#4F46E5",
    "cta_text": "#FFFFFF",
    "accent_badge": "#F59E0B"
  }},
  "layout_preset": "bottom_left_overlay",
  "image_generation_prompt": "Clean commercial advertising image prompt leaving ample negative space for text overlays"
}}
"""
    return _call_gemini_json(system_prompt, user_prompt, model=model)
