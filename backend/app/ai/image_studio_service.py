from __future__ import annotations

import base64
from datetime import datetime, timezone
import io
import json
import logging
import os
from pathlib import Path
from typing import Any
import uuid

from google import genai
from google.genai import types
from PIL import Image as PILImage
from sqlalchemy.orm import Session

from app.ai.cloudflare_ai import (
    CLOUDFLARE_IMAGE_MODELS,
    DEFAULT_CLOUDFLARE_IMAGE_MODEL,
    edit_cloudflare_image,
    generate_cloudflare_images,
    get_effective_cloudflare_credentials,
    is_cloudflare_image_model,
)
from app.ai.error_handler import AIProviderError, classify_ai_error
from app.ai.key_manager import get_effective_api_key
from app.core.config import get_settings
from app.models.models import CreativeAsset

logger = logging.getLogger("marketingflow.image_studio")

GEMINI_IMAGE_MODELS = [
    {"id": "imagen-3.0-generate-002", "label": "Google Imagen 3 (High Quality)", "provider": "google_ai_studio", "is_default": False},
    {"id": "imagen-3.0-fast-generate-001", "label": "Google Imagen 3 Fast (Quick Previews)", "provider": "google_ai_studio", "is_default": False},
    {"id": "imagen-3.0-generate-001", "label": "Google Imagen 3 (Standard)", "provider": "google_ai_studio", "is_default": False},
]

SUPPORTED_IMAGE_MODELS = CLOUDFLARE_IMAGE_MODELS + GEMINI_IMAGE_MODELS

DEFAULT_IMAGE_MODEL = DEFAULT_CLOUDFLARE_IMAGE_MODEL


def get_active_default_image_model(db: Session | None = None) -> str:
    cf_token, _, _ = get_effective_cloudflare_credentials(db)
    if cf_token:
        return DEFAULT_CLOUDFLARE_IMAGE_MODEL
    return "imagen-3.0-generate-002"

ASPECT_RATIO_MAPPING = {
    "1:1": "1:1",
    "4:5": "3:4",  # Imagen 3 standard portrait closest to 4:5
    "9:16": "9:16",
    "16:9": "16:9",
    "3:2": "4:3",
    "3:4": "3:4",
    "4:3": "4:3",
}

STYLE_PROMPT_ENHANCERS = {
    "photorealistic": "Photorealistic, hyper-detailed commercial photography, 8k resolution, crisp studio lighting, depth of field.",
    "product photography": "Clean commercial product photography, studio tabletop lighting, elegant reflections, high-end catalog presentation.",
    "cinematic": "Cinematic composition, dramatic anamorphic lighting, rich atmospheric color grading, cinematic 35mm film still.",
    "minimalist": "Minimalist aesthetic, ample negative space, elegant understated color palette, clean modern lines.",
    "modern": "Contemporary cutting-edge design, vibrant sleek aesthetics, sharp focus, polished advertising aesthetic.",
    "luxury": "Ultra-luxury branding, golden hour accent lighting, velvet and polished metallic textures, opulent editorial feel.",
    "corporate": "Professional corporate B2B advertising, clean modern office architecture, executive confident ambiance.",
    "editorial": "High-fashion Vogue-style editorial layout, sophisticated art direction, high-contrast expressive lighting.",
    "3d render": "High-end 3D octane render, smooth stylized materials, playful vibrant ambient occlusion, ray-traced reflections.",
    "illustration": "Handcrafted digital vector illustration, refined harmonious color palette, charming editorial artwork.",
    "anime": "High-detail modern anime key visual style, expressive line art, vibrant luminous background.",
    "vintage": "Vintage retro 1970s print advertisement aesthetic, gentle film grain, warm nostalgic halftone tones.",
    "bold typography": "Striking bold graphic design poster aesthetic, high-impact contrast, posterized brand visuals.",
    "indian commercial advertising style": "Vibrant Indian festive commercial advertising style, warm celebratory hues, rich marigold and golden accents, contemporary Indian urban lifestyle ambiance.",
}


def get_image_storage_dir(workspace_id: int) -> Path:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    target = settings.creatives_dir / str(workspace_id) / f"{now.year}_{now.month:02d}"
    target.mkdir(parents=True, exist_ok=True)
    return target


def compose_enhanced_image_prompt(
    prompt: str,
    brand_name: str = "",
    product_service: str = "",
    campaign_objective: str = "",
    target_audience: str = "",
    platform: str = "",
    visual_style: str = "photorealistic",
    color_palette: str = "",
    text_to_include: str = "",
) -> str:
    """Build a comprehensive, high-conversion commercial image prompt."""
    parts: list[str] = []

    # Main subject
    main_desc = prompt.strip()
    if not main_desc:
        if product_service and brand_name:
            main_desc = f"Commercial marketing visual for {product_service} by {brand_name}"
        else:
            main_desc = "Premium commercial marketing advertisement visual"
    parts.append(main_desc)

    # Style enhancer
    style_key = visual_style.strip().lower()
    enhancer = STYLE_PROMPT_ENHANCERS.get(style_key, STYLE_PROMPT_ENHANCERS["photorealistic"])
    parts.append(enhancer)

    # Audience & Context
    context_bits: list[str] = []
    if brand_name:
        context_bits.append(f"Brand: {brand_name}")
    if product_service:
        context_bits.append(f"Product: {product_service}")
    if campaign_objective:
        context_bits.append(f"Objective: {campaign_objective}")
    if target_audience:
        context_bits.append(f"Targeting: {target_audience}")
    if platform:
        context_bits.append(f"Optimized for {platform} marketing")
    if context_bits:
        parts.append(", ".join(context_bits) + ".")

    # Palette
    if color_palette.strip():
        parts.append(f"Color palette: {color_palette.strip()}.")

    # Clean ad framing: high quality without text artifacts
    parts.append("Award-winning advertising visual, professionally composed, flawless details, no watermark, no blur, no distorted elements.")

    return " ".join(parts)


def _store_generated_image_asset(
    db: Session,
    workspace_id: int,
    raw_bytes: bytes,
    title: str,
    prompt: str,
    enhanced_prompt: str,
    brand_name: str,
    product_service: str,
    platform: str,
    campaign_name: str,
    aspect_ratio: str,
    visual_style: str,
    model_used: str,
    tags: str,
    prefix: str = "creative",
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    storage_dir = get_image_storage_dir(workspace_id)
    file_id = uuid.uuid4().hex[:12]
    file_name = f"{prefix}_{file_id}.png"
    file_path = storage_dir / file_name
    file_path.write_bytes(raw_bytes)

    thumb_name = f"{prefix}_{file_id}_thumb.png"
    thumb_path = storage_dir / thumb_name
    try:
        with PILImage.open(io.BytesIO(raw_bytes)) as pil_img:
            pil_img.thumbnail((256, 256))
            pil_img.save(thumb_path, format="PNG")
    except Exception:
        thumb_name = file_name

    meta: dict[str, Any] = {
        "prompt": prompt,
        "enhanced_prompt": enhanced_prompt,
        "brand_name": brand_name,
        "product_service": product_service,
        "aspect_ratio": aspect_ratio,
        "visual_style": visual_style,
        "platform": platform,
        "raw_filename": file_name,
        "thumb_filename": thumb_name,
        "file_size_bytes": len(raw_bytes),
    }
    if extra_meta:
        meta.update(extra_meta)

    asset = CreativeAsset(
        workspace_id=workspace_id,
        title=title,
        brand_name=brand_name,
        product_service=product_service,
        asset_type="image",
        platform=platform,
        campaign_name=campaign_name,
        prompt=prompt,
        content_text=enhanced_prompt,
        content_json=json.dumps(meta),
        image_path=str(file_path),
        image_url=f"/api/ad-studio/images/file/{workspace_id}/{file_path.parent.name}/{file_name}",
        thumbnail_url=f"/api/ad-studio/images/file/{workspace_id}/{file_path.parent.name}/{thumb_name}",
        aspect_ratio=aspect_ratio,
        visual_style=visual_style,
        model_used=model_used,
        status="ready",
        tags=tags,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    return {
        "id": asset.id,
        "title": asset.title,
        "image_url": asset.image_url,
        "thumbnail_url": asset.thumbnail_url,
        "aspect_ratio": asset.aspect_ratio,
        "visual_style": asset.visual_style,
        "model_used": asset.model_used,
        "enhanced_prompt": enhanced_prompt,
        "created_at": asset.created_at.isoformat(),
    }


def generate_marketing_images(
    db: Session,
    workspace_id: int,
    prompt: str,
    brand_name: str = "",
    product_service: str = "",
    campaign_objective: str = "",
    target_audience: str = "",
    platform: str = "Instagram",
    aspect_ratio: str = "1:1",
    visual_style: str = "photorealistic",
    color_palette: str = "",
    text_to_include: str = "",
    cta_text: str = "",
    additional_instructions: str = "",
    number_of_images: int = 1,
    model: str = "",
    campaign_name: str = "",
    tags: str = "ad, creative",
) -> list[dict[str, Any]]:
    """Generate 1-4 marketing images via Cloudflare Workers AI (FLUX / SDXL) or Google Imagen 3."""
    chosen_model = (model or get_active_default_image_model(db)).strip()
    num_images = max(1, min(4, int(number_of_images or 1)))

    full_prompt = compose_enhanced_image_prompt(
        prompt=prompt,
        brand_name=brand_name,
        product_service=product_service,
        campaign_objective=campaign_objective,
        target_audience=target_audience,
        platform=platform,
        visual_style=visual_style,
        color_palette=color_palette,
        text_to_include=text_to_include,
    )
    if additional_instructions.strip():
        full_prompt += f" Note: {additional_instructions.strip()}."

    raw_images: list[bytes] = []

    if is_cloudflare_image_model(chosen_model):
        cf_token, cf_account_id, _ = get_effective_cloudflare_credentials(db)
        raw_images = generate_cloudflare_images(
            api_token=cf_token,
            account_id=cf_account_id,
            prompt=full_prompt,
            model=chosen_model,
            aspect_ratio=aspect_ratio,
            number_of_images=num_images,
        )
    else:
        api_key, _ = get_effective_api_key("google_ai_studio")
        if not api_key:
            raise AIProviderError(
                "missing_key",
                "Google AI Studio API key is not configured.",
                action_hint="Select a Cloudflare Workers AI image model or configure your Gemini API key in Settings.",
            )

        mapped_aspect = ASPECT_RATIO_MAPPING.get(aspect_ratio, "1:1")
        try:
            client = genai.Client(api_key=api_key)
            config = types.GenerateImagesConfig(
                number_of_images=num_images,
                aspect_ratio=mapped_aspect,
                output_mime_type="image/png",
                person_generation="ALLOW_ADULT",
                safety_filter_level="BLOCK_MEDIUM_AND_ABOVE",
            )
            response = client.models.generate_images(
                model=chosen_model,
                prompt=full_prompt,
                config=config,
            )
        except Exception as exc:
            logger.exception("Image generation failed with model %s", chosen_model)
            raise classify_ai_error(exc, provider="google_ai_studio", model=chosen_model)

        if not response or not getattr(response, "generated_images", None):
            raise AIProviderError(
                "empty_response",
                "No images were returned by Google Imagen. Prompt may have triggered safety filters or quota limits.",
                action_hint="Try adjusting the prompt wording or switch to a Cloudflare Workers AI image model.",
            )

        for gen_img in response.generated_images:
            raw_bytes = getattr(getattr(gen_img, "image", None), "image_bytes", None)
            if raw_bytes:
                raw_images.append(raw_bytes)

    results: list[dict[str, Any]] = []
    for idx, raw_bytes in enumerate(raw_images):
        title = f"{brand_name or 'Creative'} — {prompt[:40]} ({idx + 1})" if prompt else f"Creative Asset ({idx + 1})"
        stored = _store_generated_image_asset(
            db=db,
            workspace_id=workspace_id,
            raw_bytes=raw_bytes,
            title=title,
            prompt=prompt,
            enhanced_prompt=full_prompt,
            brand_name=brand_name,
            product_service=product_service,
            platform=platform,
            campaign_name=campaign_name,
            aspect_ratio=aspect_ratio,
            visual_style=visual_style,
            model_used=chosen_model,
            tags=tags,
            extra_meta={"color_palette": color_palette, "text_to_include": text_to_include, "cta_text": cta_text},
        )
        results.append(stored)

    if not results:
        raise AIProviderError(
            "empty_response",
            "Image generation returned empty byte data. Please try again with a revised prompt.",
        )

    return results


def edit_marketing_image_with_ai(
    db: Session,
    workspace_id: int,
    source_asset_id: int | None,
    edit_instructions: str,
    uploaded_image_bytes: bytes | None = None,
    original_filename: str = "upload.png",
    aspect_ratio: str = "1:1",
    visual_style: str = "photorealistic",
    model: str = "",
) -> dict[str, Any]:
    """Edit or re-render an existing image with Cloudflare Workers AI img2img or Google Imagen."""
    # Retrieve source image bytes
    source_bytes: bytes | None = uploaded_image_bytes
    brand_name = ""
    product_service = ""
    campaign_name = ""

    if source_asset_id:
        src = db.query(CreativeAsset).filter(CreativeAsset.id == source_asset_id, CreativeAsset.workspace_id == workspace_id).first()
        if not src:
            raise ValueError(f"Source creative asset #{source_asset_id} not found.")
        brand_name = src.brand_name
        product_service = src.product_service
        campaign_name = src.campaign_name
        p = Path(src.image_path)
        if p.exists():
            source_bytes = p.read_bytes()

    if not source_bytes:
        raise ValueError("No source image was provided for AI editing.")

    chosen_model = (model or get_active_default_image_model(db)).strip()
    storage_dir = get_image_storage_dir(workspace_id)

    # First, save original if uploaded
    orig_file_id = uuid.uuid4().hex[:12]
    orig_name = f"original_{orig_file_id}.png"
    (storage_dir / orig_name).write_bytes(source_bytes)

    # Synthesize refined edit prompt
    edit_prompt = (
        f"Modified advertising creative: {edit_instructions.strip()}. "
        f"{STYLE_PROMPT_ENHANCERS.get(visual_style.lower(), STYLE_PROMPT_ENHANCERS['photorealistic'])} "
        "Professional commercial graphic design, seamless blending, studio lighting, pristine commercial advertisement quality."
    )

    if is_cloudflare_image_model(chosen_model):
        cf_token, cf_account_id, _ = get_effective_cloudflare_credentials(db)
        edited_bytes = edit_cloudflare_image(
            api_token=cf_token,
            account_id=cf_account_id,
            source_bytes=source_bytes,
            edit_instructions=edit_prompt,
            aspect_ratio=aspect_ratio,
        )
        used_model = "@cf/runwayml/stable-diffusion-v1-5-img2img"
    else:
        api_key, _ = get_effective_api_key("google_ai_studio")
        if not api_key:
            raise AIProviderError(
                "missing_key",
                "Google AI Studio API key is not configured.",
                action_hint="Select a Cloudflare Workers AI model or configure your Gemini API key in Settings.",
            )

        used_model = chosen_model
        try:
            client = genai.Client(api_key=api_key)
            ref_img = types.RawReferenceImage(
                reference_image=types.Image.from_bytes(data=source_bytes, mime_type="image/png"),
                reference_id=1,
                reference_type="REFERENCE_TYPE_RAW",
            )
            edit_cfg = types.EditImageConfig(
                number_of_images=1,
                aspect_ratio=ASPECT_RATIO_MAPPING.get(aspect_ratio, "1:1"),
                output_mime_type="image/png",
                person_generation="ALLOW_ADULT",
                safety_filter_level="BLOCK_MEDIUM_AND_ABOVE",
            )
            resp = client.models.edit_image(
                model=chosen_model,
                prompt=edit_prompt,
                reference_images=[ref_img],
                config=edit_cfg,
            )
            gen_imgs = getattr(resp, "generated_images", [])
            if not gen_imgs or not getattr(gen_imgs[0].image, "image_bytes", None):
                raise RuntimeError("edit_image returned empty response")
            edited_bytes = gen_imgs[0].image.image_bytes
        except Exception as exc:
            logger.warning("edit_image failed (%s), attempting text-guided image generation fallback", exc)
            try:
                client = genai.Client(api_key=api_key)
                gen_cfg = types.GenerateImagesConfig(
                    number_of_images=1,
                    aspect_ratio=ASPECT_RATIO_MAPPING.get(aspect_ratio, "1:1"),
                    output_mime_type="image/png",
                )
                fallback_resp = client.models.generate_images(
                    model=chosen_model,
                    prompt=edit_prompt,
                    config=gen_cfg,
                )
                if not fallback_resp or not fallback_resp.generated_images:
                    raise classify_ai_error(exc, provider="google_ai_studio", model=chosen_model)
                edited_bytes = fallback_resp.generated_images[0].image.image_bytes
            except Exception as fallback_exc:
                raise classify_ai_error(fallback_exc, provider="google_ai_studio", model=chosen_model)

    stored = _store_generated_image_asset(
        db=db,
        workspace_id=workspace_id,
        raw_bytes=edited_bytes,
        title=f"AI Edit: {edit_instructions[:40]}",
        prompt=edit_instructions,
        enhanced_prompt=edit_prompt,
        brand_name=brand_name,
        product_service=product_service,
        platform="universal",
        campaign_name=campaign_name,
        aspect_ratio=aspect_ratio,
        visual_style=visual_style,
        model_used=used_model,
        tags="edited, ai_image",
        prefix="edited",
        extra_meta={
            "edit_instructions": edit_instructions,
            "parent_asset_id": source_asset_id,
            "original_saved_as": orig_name,
        },
    )
    stored["parent_asset_id"] = source_asset_id
    return stored
