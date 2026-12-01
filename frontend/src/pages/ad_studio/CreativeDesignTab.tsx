import React, { useState, useRef } from 'react';
import {
  Palette,
  Sparkles,
  Download,
  Bookmark,
  RefreshCw,
  Sliders,
  Type,
  Layout,
  Layers,
  Image as ImageIcon,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const CREATIVE_TYPES = [
  { id: 'product_ad', label: 'Product Advertisement' },
  { id: 'promotional_poster', label: 'Promotional Poster' },
  { id: 'sale_banner', label: 'Sale Banner (Limited Time)' },
  { id: 'brand_awareness', label: 'Brand Awareness Creative' },
  { id: 'festival', label: 'Festival / Holiday Campaign' },
  { id: 'new_launch', label: 'New Product Launch' },
  { id: 'lead_gen', label: 'Lead Generation Ad' },
  { id: 'event', label: 'Event / Webinar Announcement' },
  { id: 'corporate', label: 'Corporate B2B Advertisement' },
  { id: 'social_media', label: 'Social Media Ad' },
];

const PRESETS = [
  { id: 'ig_square', label: 'Instagram Square (1:1)', aspect: 'aspect-square max-w-[420px]' },
  { id: 'ig_portrait', label: 'Portrait Feed (4:5)', aspect: 'aspect-[4/5] max-w-[380px]' },
  { id: 'story_vertical', label: 'Story / Reel (9:16)', aspect: 'aspect-[9/16] max-w-[320px]' },
  { id: 'banner_landscape', label: 'Landscape Banner (16:9)', aspect: 'aspect-[16/9] max-w-[500px]' },
];

export function CreativeDesignTab({ workspaceId, textModel, imageModel }: { workspaceId: number; textModel: string; imageModel: string }) {
  const [creativeType, setCreativeType] = useState('product_ad');
  const [brandName, setBrandName] = useState('');
  const [productService, setProductService] = useState('');
  const [offer, setOffer] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [selectedPreset, setSelectedPreset] = useState('ig_square');

  // Overlay state
  const [headline, setHeadline] = useState('Revolutionize Your Daily Glow');
  const [subheadline, setSubheadline] = useState('Clinical grade botanical formula for effortless radiance.');
  const [badgeText, setBadgeText] = useState('LIMITED TIME 30% OFF');
  const [ctaText, setCtaText] = useState('Shop Collection');
  const [headlineColor, setHeadlineColor] = useState('#FFFFFF');
  const [subheadlineColor, setSubheadlineColor] = useState('#F1F5F9');
  const [ctaBg, setCtaBg] = useState('#4F46E5');
  const [ctaTextColor, setCtaTextColor] = useState('#FFFFFF');
  const [badgeBg, setBadgeBg] = useState('#F59E0B');
  const [overlayPosition, setOverlayPosition] = useState<'bottom_left' | 'center' | 'top_left' | 'bottom_right'>('bottom_left');
  const [fontSize, setFontSize] = useState<'sm' | 'md' | 'lg'>('md');
  const [bgImage, setBgImage] = useState<string>('https://images.unsplash.com/photo-1556228720-195a672e8a03?w=800&q=80');

  const [loading, setLoading] = useState(false);
  const [imageGenerating, setImageGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const previewCardRef = useRef<HTMLDivElement>(null);

  const handleGenerateConcept = async () => {
    if (!productService.trim()) {
      setError('Please provide a product or service name.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await adStudioApi.generateCreativeConcept({
        workspace_id: workspaceId,
        creative_type: creativeType,
        brand_name: brandName,
        product_service: productService,
        offer,
        target_audience: targetAudience,
        platform_format: selectedPreset,
        model: textModel,
      });
      const c = res.concept;
      if (c.headline) setHeadline(c.headline);
      if (c.subheadline) setSubheadline(c.subheadline);
      if (c.cta_text) setCtaText(c.cta_text);
      if (c.badge_text) setBadgeText(c.badge_text);
      if (c.suggested_colors) {
        if (c.suggested_colors.headline_color) setHeadlineColor(c.suggested_colors.headline_color);
        if (c.suggested_colors.subheadline_color) setSubheadlineColor(c.suggested_colors.subheadline_color);
        if (c.suggested_colors.cta_bg) setCtaBg(c.suggested_colors.cta_bg);
        if (c.suggested_colors.cta_text) setCtaTextColor(c.suggested_colors.cta_text);
        if (c.suggested_colors.accent_badge) setBadgeBg(c.suggested_colors.accent_badge);
      }
      // Optionally trigger image generation
      if (c.image_generation_prompt) {
        setImageGenerating(true);
        try {
          const imgRes = await adStudioApi.generateImages({
            workspace_id: workspaceId,
            prompt: c.image_generation_prompt,
            brand_name: brandName,
            product_service: productService,
            aspect_ratio: selectedPreset === 'banner_landscape' ? '16:9' : selectedPreset === 'story_vertical' ? '9:16' : '1:1',
            visual_style: 'photorealistic',
            number_of_images: 1,
            model: imageModel,
          });
          if (imgRes.images && imgRes.images[0]) {
            setBgImage(imgRes.images[0].image_url);
          }
        } catch {
          // If Imagen quota or key is not active, keep sample backdrop
        } finally {
          setImageGenerating(false);
        }
      }
    } catch (err: any) {
      setError(err.message || 'Concept generation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSaveCreative = async () => {
    try {
      await adStudioApi.saveLibraryAsset({
        workspace_id: workspaceId,
        title: `${brandName || 'Ad'} — ${headline}`,
        brand_name: brandName,
        product_service: productService,
        asset_type: 'creative_prompt',
        platform: selectedPreset,
        content_text: `${headline}\n${subheadline}\nCTA: ${ctaText}`,
        image_url: bgImage,
        tags: 'ad_creative, design',
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (err: any) {
      setError(err.message || 'Failed to save creative.');
    }
  };

  const posClasses = {
    bottom_left: 'justify-end items-start text-left',
    bottom_right: 'justify-end items-end text-right',
    center: 'justify-center items-center text-center',
    top_left: 'justify-start items-start text-left',
  }[overlayPosition];

  const headlineSizes = {
    sm: 'text-base font-bold',
    md: 'text-xl font-bold',
    lg: 'text-2xl font-black',
  }[fontSize];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Ad Creative Design Generator</h2>
          <p className="text-xs text-slate-500">
            Combine AI-rendered visuals with customizable typography overlays for instant ad creatives.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Concept Setup & Typography Controls */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <Sliders className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">Creative Direction</h3>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Creative Format</label>
              <select
                value={selectedPreset}
                onChange={(e) => setSelectedPreset(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {PRESETS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Creative Type</label>
              <select
                value={creativeType}
                onChange={(e) => setCreativeType(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {CREATIVE_TYPES.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
              <input
                type="text"
                placeholder="e.g. Lumina Skin"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Product *</label>
              <input
                type="text"
                placeholder="e.g. Daily Glow Botanical Serum"
                value={productService}
                onChange={(e) => setProductService(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Offer or Promotional Hook</label>
            <input
              type="text"
              placeholder="e.g. 40% Off First Order + Free Shipping"
              value={offer}
              onChange={(e) => setOffer(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={handleGenerateConcept}
            className="w-full py-2 px-3 bg-slate-900 hover:bg-slate-800 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 transition"
          >
            {loading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5 text-indigo-400" />}
            {loading ? 'Synthesizing Concept...' : 'AI Generate Layout & Copy'}
          </button>

          {/* Editable Text Overlays */}
          <div className="pt-3 border-t border-slate-100 space-y-3 text-xs">
            <span className="font-semibold uppercase tracking-wider text-slate-500 block">Editable Canvas Overlays</span>

            <div>
              <label className="block font-medium text-slate-700 mb-1">Badge / Tag</label>
              <input
                type="text"
                value={badgeText}
                onChange={(e) => setBadgeText(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1">Main Headline</label>
              <input
                type="text"
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg font-bold"
              />
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1">Subheadline</label>
              <textarea
                rows={2}
                value={subheadline}
                onChange={(e) => setSubheadline(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-medium text-slate-700 mb-1">CTA Button</label>
                <input
                  type="text"
                  value={ctaText}
                  onChange={(e) => setCtaText(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>
              <div>
                <label className="block font-medium text-slate-700 mb-1">Text Alignment</label>
                <select
                  value={overlayPosition}
                  onChange={(e: any) => setOverlayPosition(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                >
                  <option value="bottom_left">Bottom Left</option>
                  <option value="bottom_right">Bottom Right</option>
                  <option value="center">Centered</option>
                  <option value="top_left">Top Left</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block text-[10px] font-medium text-slate-600 mb-1">Headline Color</label>
                <input
                  type="color"
                  value={headlineColor}
                  onChange={(e) => setHeadlineColor(e.target.value)}
                  className="w-full h-7 rounded cursor-pointer border"
                />
              </div>
              <div>
                <label className="block text-[10px] font-medium text-slate-600 mb-1">CTA Color</label>
                <input
                  type="color"
                  value={ctaBg}
                  onChange={(e) => setCtaBg(e.target.value)}
                  className="w-full h-7 rounded cursor-pointer border"
                />
              </div>
              <div>
                <label className="block text-[10px] font-medium text-slate-600 mb-1">Badge Color</label>
                <input
                  type="color"
                  value={badgeBg}
                  onChange={(e) => setBadgeBg(e.target.value)}
                  className="w-full h-7 rounded cursor-pointer border"
                />
              </div>
            </div>
          </div>
        </Card>

        {/* Live Canvas Mockup */}
        <Card className="lg:col-span-7 p-6 flex flex-col items-center justify-between space-y-4">
          <div className="w-full flex items-center justify-between pb-3 border-b border-slate-100">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-800">Live Ad Preview</span>
            <div className="flex items-center gap-2">
              <button
                onClick={handleSaveCreative}
                className="px-3 py-1.5 text-xs bg-indigo-50 text-indigo-700 hover:bg-indigo-100 rounded-lg font-medium flex items-center gap-1.5 transition"
              >
                <Bookmark className="w-3.5 h-3.5" /> {saved ? 'Saved' : 'Save Creative'}
              </button>
            </div>
          </div>

          {/* Canvas Box */}
          <div className="w-full flex items-center justify-center py-4 bg-slate-50/50 rounded-xl overflow-hidden">
            <div
              ref={previewCardRef}
              className={`relative rounded-2xl overflow-hidden shadow-xl border border-slate-200 transition-all ${
                PRESETS.find((p) => p.id === selectedPreset)?.aspect || 'aspect-square max-w-[420px]'
              } w-full`}
              style={{
                backgroundImage: `url(${bgImage})`,
                backgroundSize: 'cover',
                backgroundPosition: 'center',
              }}
            >
              {/* Gradient Darkening Overlay for Readable Typography */}
              <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/40 to-black/10" />

              {/* Foreground Typography */}
              <div className={`relative h-full w-full p-6 flex flex-col ${posClasses} space-y-3`}>
                {badgeText && (
                  <span
                    className="inline-block px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider rounded-md shadow-sm"
                    style={{ backgroundColor: badgeBg, color: '#FFFFFF' }}
                  >
                    {badgeText}
                  </span>
                )}

                <h3 className={`${headlineSizes} leading-tight drop-shadow-md`} style={{ color: headlineColor }}>
                  {headline}
                </h3>

                {subheadline && (
                  <p className="text-xs leading-relaxed max-w-sm drop-shadow" style={{ color: subheadlineColor }}>
                    {subheadline}
                  </p>
                )}

                {ctaText && (
                  <button
                    type="button"
                    className="mt-1 px-4 py-2 rounded-lg text-xs font-bold shadow-lg transition transform hover:scale-105"
                    style={{ backgroundColor: ctaBg, color: ctaTextColor }}
                  >
                    {ctaText}
                  </button>
                )}
              </div>
            </div>
          </div>

          <p className="text-[11px] text-slate-400 text-center">
            Tip: Click <strong>AI Generate Layout &amp; Copy</strong> to let Gemini recommend layout directions and color combinations.
          </p>
        </Card>
      </div>
    </div>
  );
}
