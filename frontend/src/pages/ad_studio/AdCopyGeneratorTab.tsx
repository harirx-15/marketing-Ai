import React, { useState } from 'react';
import {
  Megaphone,
  Sparkles,
  Copy,
  Check,
  Bookmark,
  RefreshCw,
  Sliders,
  CheckCircle2,
  AlertCircle,
  Layers,
  ArrowRight,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const PLATFORMS = [
  { id: 'meta', label: 'Meta Ads (Facebook & Instagram)' },
  { id: 'google_ads', label: 'Google Ads (Search & Performance Max)' },
  { id: 'linkedin', label: 'LinkedIn Ads (B2B Sponsored Content)' },
  { id: 'instagram', label: 'Instagram (Reels & Feed Captions)' },
  { id: 'youtube', label: 'YouTube (Video Ads & Descriptions)' },
];

export function AdCopyGeneratorTab({ workspaceId, textModel }: { workspaceId: number; textModel: string }) {
  const [activeMode, setActiveMode] = useState<'platform' | 'ab_testing'>('platform');

  const [brandName, setBrandName] = useState('');
  const [productService, setProductService] = useState('');
  const [productBenefits, setProductBenefits] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [platform, setPlatform] = useState('meta');
  const [campaignObjective, setCampaignObjective] = useState('Conversions');
  const [offer, setOffer] = useState('');
  const [price, setPrice] = useState('');
  const [cta, setCta] = useState('Get Started');
  const [tone, setTone] = useState('Persuasive');
  const [keywords, setKeywords] = useState('');
  const [competitorPositioning, setCompetitorPositioning] = useState('');
  const [additionalInstructions, setAdditionalInstructions] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const [platformData, setPlatformData] = useState<any>(null);
  const [abData, setAbData] = useState<any>(null);

  const handleGenerate = async () => {
    if (!productService.trim()) {
      setError('Please provide a product or service name.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      if (activeMode === 'platform') {
        const res = await adStudioApi.generateAdCopy({
          workspace_id: workspaceId,
          brand_name: brandName,
          product_service: productService,
          product_benefits: productBenefits,
          target_audience: targetAudience,
          platform,
          campaign_objective: campaignObjective,
          offer,
          price,
          cta,
          tone,
          keywords,
          competitor_positioning: competitorPositioning,
          additional_instructions: additionalInstructions,
          model: textModel,
        });
        setPlatformData(res.data);
      } else {
        const res = await adStudioApi.generateAdCopyAB({
          workspace_id: workspaceId,
          brand_name: brandName,
          product_service: productService,
          product_benefits: productBenefits,
          target_audience: targetAudience,
          platform: PLATFORMS.find((p) => p.id === platform)?.label || 'Meta Ads',
          offer,
          cta,
          additional_instructions: additionalInstructions,
          model: textModel,
        });
        setAbData(res.data);
      }
    } catch (err: any) {
      setError(err.message || 'Ad copy generation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleSaveToLibrary = async (title: string, content: string) => {
    try {
      await adStudioApi.saveLibraryAsset({
        workspace_id: workspaceId,
        title: `${brandName || 'Ad'} — ${title}`,
        brand_name: brandName,
        product_service: productService,
        asset_type: 'ad_copy',
        platform,
        content_text: content,
        tags: `${platform}, ad_copy`,
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (err: any) {
      setError(err.message || 'Failed to save to library');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">AI Ad Copy &amp; A/B Split Testing</h2>
          <p className="text-xs text-slate-500">
            Generate high-converting paid search and social ads with character limit validation.
          </p>
        </div>

        <div className="flex bg-slate-100 p-1 rounded-lg">
          <button
            onClick={() => setActiveMode('platform')}
            className={`px-3 py-1 text-xs font-medium rounded-md transition ${
              activeMode === 'platform' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
            }`}
          >
            Platform Templates
          </button>
          <button
            onClick={() => setActiveMode('ab_testing')}
            className={`px-3 py-1 text-xs font-medium rounded-md transition ${
              activeMode === 'ab_testing' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
            }`}
          >
            5-Way A/B Testing Suite
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Form Inputs */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <Megaphone className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">
              {activeMode === 'platform' ? 'Platform Ad Setup' : 'A/B Testing Variables'}
            </h3>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
              <input
                type="text"
                placeholder="e.g. ApexFitness"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Product or Service *</label>
              <input
                type="text"
                placeholder="e.g. Smart Home Gym System"
                value={productService}
                onChange={(e) => setProductService(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Key Product Benefits</label>
            <textarea
              rows={2}
              placeholder="e.g. AI personal trainer in your mirror, zero bulky weights, 200+ live classes"
              value={productBenefits}
              onChange={(e) => setProductBenefits(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Target Platform</label>
              <select
                value={platform}
                onChange={(e) => setPlatform(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {PLATFORMS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Objective</label>
              <input
                type="text"
                value={campaignObjective}
                onChange={(e) => setCampaignObjective(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Special Offer</label>
              <input
                type="text"
                placeholder="e.g. Get $300 Off + Free Mat"
                value={offer}
                onChange={(e) => setOffer(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Price (Optional)</label>
              <input
                type="text"
                placeholder="e.g. $49/mo or ₹24,999"
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">CTA</label>
              <input
                type="text"
                value={cta}
                onChange={(e) => setCta(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Tone</label>
              <input
                type="text"
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Target Audience</label>
            <input
              type="text"
              placeholder="e.g. Busy urban professionals who work from home"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          {error && (
            <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg flex items-start gap-2 text-xs text-rose-800">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="button"
            disabled={loading}
            onClick={handleGenerate}
            className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 transition"
          >
            {loading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            {loading ? 'Writing Ad Creatives...' : activeMode === 'platform' ? 'Generate Platform Ad Copy' : 'Generate 5-Way A/B Test'}
          </button>
        </Card>

        {/* Output Results */}
        <Card className="lg:col-span-7 p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-800">
                {activeMode === 'platform' ? 'Ad Creative Output' : 'A/B Test Comparison'}
              </span>
              {saved && <Badge variant="emerald">Saved to Library</Badge>}
            </div>
          </div>

          {loading ? (
            <LoadingState message="Formulating ad variations with Gemini 2.5 Flash..." />
          ) : activeMode === 'platform' && platformData ? (
            <div className="space-y-4 text-xs">
              {/* Google Ads specific display with character counting */}
              {platform === 'google_ads' ? (
                <div className="space-y-4">
                  <div>
                    <div className="flex justify-between items-center mb-1.5">
                      <span className="font-semibold text-slate-800">Responsive Search Headlines (Max 30 chars each):</span>
                      <span className="text-[11px] text-emerald-700 font-medium">Validated &le; 30 chars</span>
                    </div>
                    <div className="space-y-1.5">
                      {(platformData.headlines || []).map((h: string, i: number) => (
                        <div key={i} className="flex items-center justify-between p-2 bg-slate-50 border border-slate-200 rounded-lg">
                          <span className="font-medium text-slate-900">{h}</span>
                          <div className="flex items-center gap-2">
                            <span className={`text-[11px] font-mono ${h.length > 30 ? 'text-rose-600 font-bold' : 'text-slate-500'}`}>
                              {h.length}/30
                            </span>
                            <button
                              onClick={() => handleCopy(h, `h-${i}`)}
                              className="p-1 hover:bg-slate-200 rounded"
                            >
                              {copiedKey === `h-${i}` ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3 text-slate-500" />}
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between items-center mb-1.5">
                      <span className="font-semibold text-slate-800">Search Descriptions (Max 90 chars each):</span>
                      <span className="text-[11px] text-emerald-700 font-medium">Validated &le; 90 chars</span>
                    </div>
                    <div className="space-y-1.5">
                      {(platformData.descriptions || []).map((d: string, i: number) => (
                        <div key={i} className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg flex items-start justify-between gap-2">
                          <p className="text-slate-800 leading-relaxed">{d}</p>
                          <div className="flex items-center gap-2 shrink-0">
                            <span className={`text-[11px] font-mono ${d.length > 90 ? 'text-rose-600 font-bold' : 'text-slate-500'}`}>
                              {d.length}/90
                            </span>
                            <button
                              onClick={() => handleCopy(d, `d-${i}`)}
                              className="p-1 hover:bg-slate-200 rounded"
                            >
                              {copiedKey === `d-${i}` ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3 text-slate-500" />}
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                /* Social / Meta / LinkedIn / Instagram generic platform display */
                <div className="space-y-3">
                  {platformData.headlines && (
                    <div className="space-y-1.5">
                      <span className="font-semibold text-slate-800 block">Headlines:</span>
                      {platformData.headlines.map((h: string, i: number) => (
                        <div key={i} className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg flex items-center justify-between">
                          <span className="font-semibold text-slate-900">{h}</span>
                          <button onClick={() => handleCopy(h, `h-${i}`)} className="p-1 hover:bg-slate-200 rounded">
                            {copiedKey === `h-${i}` ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3 text-slate-500" />}
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {platformData.primary_texts && (
                    <div className="space-y-1.5">
                      <span className="font-semibold text-slate-800 block">Primary Copy Variations:</span>
                      {platformData.primary_texts.map((t: string, i: number) => (
                        <div key={i} className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-2">
                          <p className="text-slate-800 whitespace-pre-line leading-relaxed">{t}</p>
                          <div className="flex justify-between items-center pt-2 border-t border-slate-200">
                            <span className="text-[11px] text-slate-400">{t.split(/\s+/).length} words</span>
                            <div className="flex items-center gap-1.5">
                              <button
                                onClick={() => handleCopy(t, `p-${i}`)}
                                className="px-2 py-1 bg-white border border-slate-300 rounded text-[11px] hover:bg-slate-100 flex items-center gap-1"
                              >
                                {copiedKey === `p-${i}` ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />} Copy
                              </button>
                              <button
                                onClick={() => handleSaveToLibrary(`Primary Copy ${i + 1}`, t)}
                                className="px-2 py-1 bg-white border border-slate-300 rounded text-[11px] hover:bg-slate-100 flex items-center gap-1"
                              >
                                <Bookmark className="w-3 h-3" /> Save
                              </button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {platformData.hashtags && platformData.hashtags.length > 0 && (
                    <div className="flex flex-wrap gap-1 pt-1">
                      {platformData.hashtags.map((h: string, idx: number) => (
                        <span key={idx} className="bg-indigo-50 text-indigo-700 text-[11px] px-2 py-0.5 rounded-full font-medium">
                          #{h.replace(/^#/, '')}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : activeMode === 'ab_testing' && abData ? (
            /* 5-Way A/B Test Variations Side-by-Side */
            <div className="space-y-3 text-xs">
              <div className="p-3 bg-indigo-50 border border-indigo-100 rounded-lg text-indigo-950">
                <span className="font-semibold block mb-0.5">Split-Testing Directive</span>
                <p className="text-[11px] text-slate-700">{abData.testing_recommendation}</p>
              </div>

              <div className="space-y-3">
                {(abData.variations || []).map((v: any) => (
                  <div key={v.version} className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="w-6 h-6 rounded-full bg-indigo-600 text-white font-bold flex items-center justify-center text-xs">
                          {v.version}
                        </span>
                        <strong className="text-slate-900">{v.angle}</strong>
                      </div>
                      <Badge variant="indigo">{v.target_psychology}</Badge>
                    </div>

                    <div className="p-2 bg-white border border-slate-200 rounded-lg">
                      <span className="text-[10px] uppercase font-bold text-slate-400 block mb-0.5">Headline &amp; Hook</span>
                      <p className="font-bold text-slate-900">{v.headline}</p>
                      <p className="text-slate-600 italic mt-0.5">{v.hook}</p>
                    </div>

                    <p className="text-slate-700 leading-relaxed bg-white p-2.5 border border-slate-200 rounded-lg whitespace-pre-line">
                      {v.body}
                    </p>

                    <div className="flex justify-between items-center pt-1">
                      <span className="text-[11px] font-semibold text-indigo-700">CTA: {v.cta}</span>
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleCopy(`${v.headline}\n\n${v.body}\n\n${v.cta}`, `ab-${v.version}`)}
                          className="px-2.5 py-1 bg-white border border-slate-300 rounded text-[11px] hover:bg-slate-100 flex items-center gap-1"
                        >
                          {copiedKey === `ab-${v.version}` ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />} Copy Variation
                        </button>
                        <button
                          onClick={() => handleSaveToLibrary(`Variation ${v.version} (${v.angle})`, `${v.headline}\n\n${v.body}\n\nCTA: ${v.cta}`)}
                          className="px-2.5 py-1 bg-white border border-slate-300 rounded text-[11px] hover:bg-slate-100 flex items-center gap-1"
                        >
                          <Bookmark className="w-3 h-3" /> Save
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="text-center py-20 text-slate-400 text-xs space-y-2">
              <Megaphone className="w-8 h-8 mx-auto text-slate-300" />
              <p>Fill in product details and click Generate to create copy and side-by-side variations.</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
