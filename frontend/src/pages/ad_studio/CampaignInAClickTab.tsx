import React, { useState } from 'react';
import {
  Rocket,
  Sparkles,
  Bookmark,
  RefreshCw,
  Copy,
  Check,
  Calendar,
  Layers,
  FileText,
  Mail,
  Megaphone,
  Share2,
  TrendingUp,
  Image as ImageIcon,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

export function CampaignInAClickTab({ workspaceId, textModel }: { workspaceId: number; textModel: string }) {
  const [brandName, setBrandName] = useState('');
  const [productService, setProductService] = useState('');
  const [campaignObjective, setCampaignObjective] = useState('Product Launch');
  const [targetAudience, setTargetAudience] = useState('');
  const [duration, setDuration] = useState('30 days');
  const [budget, setBudget] = useState('₹50,000 / $600');
  const [offer, setOffer] = useState('');
  const [platform, setPlatform] = useState('cross-platform');
  const [tone, setTone] = useState('Professional & Persuasive');
  const [marketLocation, setMarketLocation] = useState('India & Global');
  const [additionalInstructions, setAdditionalInstructions] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const [campaign, setCampaign] = useState<any>(null);
  const [activeTab, setActiveTab] = useState<'strategy' | 'ads' | 'social' | 'blog' | 'email' | 'schedule'>('strategy');

  const handleGenerateFullCampaign = async () => {
    if (!productService.trim()) {
      setError('Please provide a product or service name.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await adStudioApi.generateCampaign({
        workspace_id: workspaceId,
        brand_name: brandName,
        product_service: productService,
        campaign_objective: campaignObjective,
        target_audience: targetAudience,
        duration,
        budget,
        offer,
        platform,
        tone,
        market_location: marketLocation,
        additional_instructions: additionalInstructions,
        model: textModel,
      });
      setCampaign(res.campaign);
      setActiveTab('strategy');
    } catch (err: any) {
      setError(err.message || 'Campaign generation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSaveCampaign = async () => {
    if (!campaign) return;
    try {
      await adStudioApi.saveCampaign({
        workspace_id: workspaceId,
        campaign_name: campaign.campaign_name,
        brand_name: brandName,
        product_service: productService,
        campaign_objective: campaignObjective,
        target_audience: targetAudience,
        duration,
        budget,
        market_location: marketLocation,
        tone,
        platform,
        strategy: {
          concept: campaign.campaign_concept,
          messaging: campaign.core_messaging,
          value_prop: campaign.value_proposition,
          pain_points: campaign.customer_pain_points,
        },
        headlines: campaign.headlines || [],
        ad_copy: campaign.ad_copy_variations || [],
        social_posts: campaign.social_posts || [],
        blog_draft: campaign.blog_article_draft || {},
        email_draft: campaign.email_marketing_draft || {},
        image_prompts: campaign.image_creative_prompts || [],
        cta_variations: campaign.cta_variations || [],
        schedule_recommendation: campaign.content_schedule_recommendation || [],
        ab_testing_strategy: campaign.ab_testing_strategy || '',
        kpis_to_monitor: campaign.kpis_to_monitor || [],
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (err: any) {
      setError(err.message || 'Failed to save campaign.');
    }
  };

  const handleCopy = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Campaign-in-a-Click</h2>
          <p className="text-xs text-slate-500">
            Generate 360&deg; integrated marketing campaigns: Strategy, Ad Copy, Social Posts, Blog, Email, and Schedule.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Campaign Input Configuration */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <Rocket className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">Campaign Parameters</h3>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
              <input
                type="text"
                placeholder="e.g. HealthBridge"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Product / Offering *</label>
              <input
                type="text"
                placeholder="e.g. Telehealth Membership"
                value={productService}
                onChange={(e) => setProductService(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Objective</label>
              <input
                type="text"
                value={campaignObjective}
                onChange={(e) => setCampaignObjective(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Duration</label>
              <input
                type="text"
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Budget</label>
              <input
                type="text"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Target Market</label>
              <input
                type="text"
                value={marketLocation}
                onChange={(e) => setMarketLocation(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Target Audience</label>
            <input
              type="text"
              placeholder="e.g. Working parents seeking accessible 24/7 pediatric care"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Special Promotion / Hook</label>
            <input
              type="text"
              placeholder="e.g. First month free with annual plan"
              value={offer}
              onChange={(e) => setOffer(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Tone &amp; Style</label>
            <input
              type="text"
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={handleGenerateFullCampaign}
            className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 transition"
          >
            {loading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            {loading ? 'Synthesizing 360° Campaign...' : 'Generate Full Campaign'}
          </button>
        </Card>

        {/* Campaign Workspace */}
        <Card className="lg:col-span-7 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-800">
                {campaign?.campaign_name || 'Campaign Package'}
              </span>
              {campaign && <Badge variant="emerald">{duration}</Badge>}
            </div>

            {campaign && (
              <button
                onClick={handleSaveCampaign}
                className="px-3 py-1.5 text-xs bg-indigo-50 text-indigo-700 hover:bg-indigo-100 rounded-lg font-medium flex items-center gap-1.5 transition"
              >
                <Bookmark className="w-3.5 h-3.5" /> {saved ? 'Saved' : 'Save Package'}
              </button>
            )}
          </div>

          {loading ? (
            <LoadingState message="Drafting multi-channel campaign strategy and copy with Gemini 2.5 Flash..." />
          ) : campaign ? (
            <div className="space-y-4 text-xs">
              {/* Campaign Tabs */}
              <div className="flex flex-wrap gap-1 border-b border-slate-200 pb-2">
                {[
                  { id: 'strategy', label: 'Strategy & Concept', icon: Layers },
                  { id: 'ads', label: 'Paid Ad Copy', icon: Megaphone },
                  { id: 'social', label: 'Social Posts', icon: Share2 },
                  { id: 'blog', label: 'Blog Draft', icon: FileText },
                  { id: 'email', label: 'Email Copy', icon: Mail },
                  { id: 'schedule', label: 'Schedule & KPIs', icon: Calendar },
                ].map((t) => {
                  const Icon = t.icon;
                  return (
                    <button
                      key={t.id}
                      onClick={() => setActiveTab(t.id as any)}
                      className={`px-3 py-1.5 rounded-lg font-medium transition flex items-center gap-1.5 text-xs ${
                        activeTab === t.id ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" /> {t.label}
                    </button>
                  );
                })}
              </div>

              {/* Sub-tab panels */}
              {activeTab === 'strategy' && (
                <div className="space-y-3">
                  <div className="p-3 bg-indigo-50/70 border border-indigo-100 rounded-lg space-y-1">
                    <span className="text-[10px] font-bold text-indigo-700 uppercase">Core Concept</span>
                    <p className="font-semibold text-slate-900 text-sm">{campaign.campaign_concept}</p>
                    <p className="text-slate-700 mt-1 italic">{campaign.core_messaging}</p>
                  </div>

                  <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-1">
                    <span className="font-semibold text-slate-800">Value Proposition</span>
                    <p className="text-slate-700">{campaign.value_proposition}</p>
                  </div>

                  <div>
                    <span className="font-semibold text-slate-800 block mb-1">Target Customer Pain Points:</span>
                    <ul className="list-disc list-inside space-y-1 text-slate-600">
                      {(campaign.customer_pain_points || []).map((p: string, i: number) => (
                        <li key={i}>{p}</li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <span className="font-semibold text-slate-800 block mb-1">Key Visual Creative Prompts:</span>
                    <div className="space-y-1.5">
                      {(campaign.image_creative_prompts || []).map((img: any, i: number) => (
                        <div key={i} className="p-2 bg-slate-50 border border-slate-200 rounded text-slate-700">
                          <strong>{img.concept_name}:</strong> {img.prompt}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'ads' && (
                <div className="space-y-3">
                  {(campaign.ad_copy_variations || []).map((ad: any, i: number) => (
                    <div key={i} className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-1">
                      <div className="flex justify-between items-center">
                        <Badge variant="indigo">{ad.platform}</Badge>
                        <button
                          onClick={() => handleCopy(`${ad.headline}\n${ad.body}\nCTA: ${ad.cta}`, `ad-${i}`)}
                          className="text-[11px] text-slate-500 hover:text-slate-800"
                        >
                          {copiedKey === `ad-${i}` ? 'Copied' : 'Copy'}
                        </button>
                      </div>
                      <p className="font-bold text-slate-900 mt-1">{ad.headline}</p>
                      <p className="text-slate-700">{ad.body}</p>
                      <p className="text-[11px] font-semibold text-indigo-700 pt-1">CTA: {ad.cta}</p>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === 'social' && (
                <div className="space-y-3">
                  {(campaign.social_posts || []).map((post: any, i: number) => (
                    <div key={i} className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-1.5">
                      <div className="flex justify-between items-center">
                        <Badge variant="slate">{post.platform}</Badge>
                        <button
                          onClick={() => handleCopy(`${post.hook}\n\n${post.caption}\n\n${post.cta}`, `soc-${i}`)}
                          className="text-[11px] text-slate-500 hover:text-slate-800"
                        >
                          {copiedKey === `soc-${i}` ? 'Copied' : 'Copy'}
                        </button>
                      </div>
                      <p className="font-semibold text-slate-900">{post.hook}</p>
                      <p className="text-slate-700 whitespace-pre-line">{post.caption}</p>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === 'blog' && (
                <div className="space-y-3">
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg">
                    <span className="text-[10px] font-bold text-indigo-700 uppercase">Supporting Blog Headline</span>
                    <h4 className="font-bold text-slate-900 text-sm mt-0.5">{campaign.blog_article_draft?.title}</h4>
                    <p className="text-slate-600 mt-2">{campaign.blog_article_draft?.summary}</p>
                  </div>
                </div>
              )}

              {activeTab === 'email' && (
                <div className="space-y-3">
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-2">
                    <span className="text-[10px] font-bold text-indigo-700 uppercase">Suggested Subject Lines</span>
                    <ul className="list-disc list-inside space-y-0.5 text-slate-800">
                      {(campaign.email_marketing_draft?.subject_lines || []).map((s: string, idx: number) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ul>
                    <div className="pt-2 border-t border-slate-200">
                      <span className="text-[10px] font-bold text-slate-400 block mb-1">Email Body Draft</span>
                      <p className="text-slate-700 whitespace-pre-line leading-relaxed">{campaign.email_marketing_draft?.body_text}</p>
                    </div>
                  </div>
                </div>
              )}

              {activeTab === 'schedule' && (
                <div className="space-y-3">
                  <span className="font-semibold text-slate-800 block">4-Week Content Flight Plan:</span>
                  {(campaign.content_schedule_recommendation || []).map((w: any, i: number) => (
                    <div key={i} className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg flex items-start gap-2">
                      <span className="w-5 h-5 rounded-full bg-indigo-600 text-white font-bold text-[10px] flex items-center justify-center shrink-0">
                        {w.week}
                      </span>
                      <div>
                        <strong className="text-slate-900">{w.theme}</strong>
                        <p className="text-slate-600 mt-0.5">{w.actions}</p>
                      </div>
                    </div>
                  ))}

                  <div className="p-3 bg-indigo-50/60 border border-indigo-100 rounded-lg text-indigo-950 mt-4">
                    <span className="font-bold flex items-center gap-1.5 mb-1">
                      <TrendingUp className="w-3.5 h-3.5 text-indigo-600" /> Target KPIs to Track:
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {(campaign.kpis_to_monitor || []).map((k: string, i: number) => (
                        <span key={i} className="px-2 py-0.5 bg-white border border-indigo-200 rounded text-[11px] font-medium text-indigo-900">
                          {k}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-20 text-slate-400 text-xs space-y-2">
              <Rocket className="w-8 h-8 mx-auto text-slate-300" />
              <p>Configure campaign parameters on the left and click Generate Full Campaign to produce all cross-channel assets.</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
