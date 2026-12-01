import React, { useState } from 'react';
import {
  Sparkles,
  Copy,
  Check,
  Bookmark,
  RefreshCw,
  Scissors,
  Maximize2,
  Globe,
  Sliders,
  Search,
  Download,
  AlertCircle,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const CONTENT_TYPES = [
  'Social media post',
  'Advertisement',
  'Blog article',
  'Product description',
  'Email marketing copy',
  'Landing page content',
  'Website content',
  'Promotional announcement',
  'Press release',
  'Video script',
  'YouTube description',
  'Short-form video script',
  'SEO content',
  'Marketing slogans',
  'Brand messaging',
];

const TONES = [
  'Professional',
  'Friendly',
  'Conversational',
  'Premium',
  'Luxury',
  'Funny',
  'Persuasive',
  'Emotional',
  'Informative',
  'Urgent',
  'Educational',
];

const PLATFORMS = [
  'Instagram',
  'Facebook',
  'LinkedIn',
  'Google Ads',
  'YouTube',
  'Website',
  'Blog',
  'WhatsApp',
  'Email',
  'X',
  'Pinterest',
];

export function ContentStudioTab({ workspaceId, textModel }: { workspaceId: number; textModel: string }) {
  const [brandName, setBrandName] = useState('');
  const [productService, setProductService] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [industry, setIndustry] = useState('');
  const [campaignObjective, setCampaignObjective] = useState('');
  const [platform, setPlatform] = useState('Instagram');
  const [contentType, setContentType] = useState('Social media post');
  const [tone, setTone] = useState('Professional');
  const [keywords, setKeywords] = useState('');
  const [language, setLanguage] = useState('English');
  const [cta, setCta] = useState('');
  const [additionalInstructions, setAdditionalInstructions] = useState('');

  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [saved, setSaved] = useState(false);

  const [result, setResult] = useState<{
    title: string;
    content: string;
    hook?: string;
    call_to_action?: string;
    hashtags?: string[];
    meta?: any;
  } | null>(null);

  const [editableContent, setEditableContent] = useState('');

  const handleGenerate = async () => {
    setLoading(true);
    setError(null);
    setSaved(false);
    try {
      const res = await adStudioApi.generateContent({
        workspace_id: workspaceId,
        brand_name: brandName,
        product_service: productService,
        target_audience: targetAudience,
        industry,
        campaign_objective: campaignObjective,
        platform,
        content_type: contentType,
        tone,
        keywords,
        language,
        cta,
        additional_instructions: additionalInstructions,
        model: textModel,
      });
      setResult(res.data);
      setEditableContent(res.data.content);
    } catch (err: any) {
      setError(err.message || 'Generation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleTransformAction = async (action: string, targetParam = '') => {
    if (!editableContent.trim()) return;
    setActionLoading(true);
    setError(null);
    try {
      const res = await adStudioApi.transformContent({
        action,
        current_content: editableContent,
        target_param: targetParam,
        model: textModel,
      });
      setEditableContent(res.data.transformed_content);
    } catch (err: any) {
      setError(err.message || `Action ${action} failed.`);
    } finally {
      setActionLoading(false);
    }
  };

  const handleCopy = () => {
    navigator.clipboard.writeText(editableContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleSaveToLibrary = async () => {
    if (!editableContent.trim()) return;
    try {
      await adStudioApi.saveLibraryAsset({
        workspace_id: workspaceId,
        title: result?.title || `${brandName || 'Brand'} ${contentType}`,
        brand_name: brandName,
        product_service: productService,
        asset_type: 'content',
        platform,
        content_text: editableContent,
        tags: `${contentType.toLowerCase()}, ${platform.toLowerCase()}`,
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 2500);
    } catch (err: any) {
      setError(err.message || 'Failed to save to Creative Library.');
    }
  };

  const handleDownload = () => {
    const blob = new Blob([editableContent], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${brandName || 'content'}_${contentType.toLowerCase().replace(/\s+/g, '_')}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Content Studio</h2>
          <p className="text-xs text-slate-500">Universal marketing copy generator powered by Google Gemini.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Input Parameters Panel */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <Sparkles className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">Content Inputs</h3>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
              <input
                type="text"
                placeholder="e.g. Aura Naturals"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Product or Service</label>
              <input
                type="text"
                placeholder="e.g. Organic Vitamin C Serum"
                value={productService}
                onChange={(e) => setProductService(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Platform</label>
              <select
                value={platform}
                onChange={(e) => setPlatform(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {PLATFORMS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Content Type</label>
              <select
                value={contentType}
                onChange={(e) => setContentType(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {CONTENT_TYPES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Tone</label>
              <select
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {TONES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Language</label>
              <input
                type="text"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Target Audience</label>
            <input
              type="text"
              placeholder="e.g. Women 25-45 looking for clean skincare"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Campaign Objective</label>
              <input
                type="text"
                placeholder="e.g. Black Friday Sale"
                value={campaignObjective}
                onChange={(e) => setCampaignObjective(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Call to Action (CTA)</label>
              <input
                type="text"
                placeholder="e.g. Shop with 30% Off"
                value={cta}
                onChange={(e) => setCta(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Keywords</label>
            <input
              type="text"
              placeholder="e.g. clean beauty, glowing skin, antioxidant"
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Additional Guidance</label>
            <textarea
              rows={2}
              placeholder="e.g. Include 3 bullet points highlighting dermatological testing"
              value={additionalInstructions}
              onChange={(e) => setAdditionalInstructions(e.target.value)}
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
            {loading ? 'Generating Content...' : 'Generate Content'}
          </button>
        </Card>

        {/* Output Workspace & Actions */}
        <Card className="lg:col-span-7 p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-800">Workspace Editor</span>
                {result && <Badge variant="indigo">{platform}</Badge>}
                {result && <Badge variant="slate">{contentType}</Badge>}
              </div>

              {result && (
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={handleCopy}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600 transition"
                    title="Copy to clipboard"
                  >
                    {copied ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={handleSaveToLibrary}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600 transition"
                    title="Save to Creative Library"
                  >
                    {saved ? <Check className="w-4 h-4 text-emerald-600" /> : <Bookmark className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={handleDownload}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600 transition"
                    title="Download Markdown"
                  >
                    <Download className="w-4 h-4" />
                  </button>
                </div>
              )}
            </div>

            {loading ? (
              <LoadingState message="Drafting content with Google Gemini..." />
            ) : editableContent ? (
              <div className="space-y-3">
                {result?.title && (
                  <div className="p-2.5 bg-indigo-50/60 border border-indigo-100 rounded-lg">
                    <span className="text-[10px] uppercase font-semibold text-indigo-700 block mb-0.5">Title / Headline</span>
                    <p className="text-xs font-semibold text-slate-900">{result.title}</p>
                  </div>
                )}

                <div>
                  <textarea
                    rows={12}
                    value={editableContent}
                    onChange={(e) => setEditableContent(e.target.value)}
                    className="w-full p-3 font-mono text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 text-slate-800 bg-white leading-relaxed"
                  />
                  <div className="flex justify-between items-center text-[11px] text-slate-400 mt-1">
                    <span>{editableContent.split(/\s+/).filter(Boolean).length} words &bull; {editableContent.length} characters</span>
                    {actionLoading && <span className="text-indigo-600 animate-pulse font-medium">Refining content...</span>}
                  </div>
                </div>

                {result?.hashtags && result.hashtags.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {result.hashtags.map((h, i) => (
                      <span key={i} className="text-[11px] text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded-full font-medium">
                        #{h.replace(/^#/, '')}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-20 text-slate-400 text-xs space-y-2">
                <Sparkles className="w-8 h-8 mx-auto text-slate-300" />
                <p>Configure parameters on the left and click <strong>Generate Content</strong> to create campaign-ready copy.</p>
              </div>
            )}
          </div>

          {/* Quick AI Refine Toolbar */}
          {editableContent && (
            <div className="pt-3 border-t border-slate-100">
              <span className="text-[10px] uppercase font-semibold text-slate-400 block mb-2">AI Refinement Toolbar</span>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('rewrite')}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <RefreshCw className="w-3 h-3 text-indigo-600" /> Rewrite
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('shorten')}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <Scissors className="w-3 h-3 text-indigo-600" /> Shorten
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('expand')}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <Maximize2 className="w-3 h-3 text-indigo-600" /> Expand
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('improve_seo', keywords || brandName)}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <Search className="w-3 h-3 text-indigo-600" /> Improve SEO
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('change_tone', 'Luxury & Premium')}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <Sliders className="w-3 h-3 text-indigo-600" /> Luxury Tone
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('change_tone', 'Urgent & Scarcity')}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <Sliders className="w-3 h-3 text-indigo-600" /> Urgent Tone
                </button>
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => handleTransformAction('translate', 'Spanish')}
                  className="px-2.5 py-1 text-xs border border-slate-200 hover:bg-slate-50 rounded-md font-medium text-slate-700 inline-flex items-center gap-1"
                >
                  <Globe className="w-3 h-3 text-indigo-600" /> Translate (ES)
                </button>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
