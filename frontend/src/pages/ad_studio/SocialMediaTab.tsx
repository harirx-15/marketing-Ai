import React, { useState } from 'react';
import {
  Share2,
  Sparkles,
  Bookmark,
  RefreshCw,
  Copy,
  Check,
  Video,
  List,
  Layers,
  MessageSquare,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const PLATFORMS = [
  'Instagram',
  'LinkedIn',
  'X (Twitter)',
  'Facebook',
  'YouTube Shorts',
  'WhatsApp Business',
  'Pinterest',
];

export function SocialMediaTab({ workspaceId, textModel }: { workspaceId: number; textModel: string }) {
  const [brandName, setBrandName] = useState('');
  const [productService, setProductService] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>(['Instagram', 'LinkedIn', 'X (Twitter)']);
  const [packType, setPackType] = useState('weekly');
  const [objective, setObjective] = useState('Audience Engagement & Community');
  const [tone, setTone] = useState('Conversational & Educational');
  const [theme, setTheme] = useState('');
  const [cta, setCta] = useState('Comment below or link in bio');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [packData, setPackData] = useState<any>(null);

  const togglePlatform = (p: string) => {
    setSelectedPlatforms((prev) => (prev.includes(p) ? prev.filter((item) => item !== p) : [...prev, p]));
  };

  const handleGenerate = async () => {
    if (!productService.trim()) {
      setError('Please provide a product or brand focus.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await adStudioApi.generateSocialPack({
        workspace_id: workspaceId,
        brand_name: brandName,
        product_service: productService,
        target_audience: targetAudience,
        platforms: selectedPlatforms,
        pack_type: packType,
        objective,
        tone,
        topics_or_theme: theme,
        cta,
        model: textModel,
      });
      setPackData(res.pack);
    } catch (err: any) {
      setError(err.message || 'Social pack generation failed.');
    } finally {
      setLoading(false);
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
          <h2 className="text-lg font-semibold text-slate-900">Social Media Content Suite</h2>
          <p className="text-xs text-slate-500">
            Generate full weekly or monthly content batches: Carousel slide-by-slide outlines, Reel scripts, hooks, and hashtags.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Form Inputs */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <Share2 className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">Content Batch Setup</h3>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
              <input
                type="text"
                placeholder="e.g. CodePulse"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Product / Topic *</label>
              <input
                type="text"
                placeholder="e.g. AI Developer Tool"
                value={productService}
                onChange={(e) => setProductService(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1.5">Target Platforms</label>
            <div className="flex flex-wrap gap-1.5">
              {PLATFORMS.map((p) => {
                const active = selectedPlatforms.includes(p);
                return (
                  <button
                    key={p}
                    type="button"
                    onClick={() => togglePlatform(p)}
                    className={`px-2.5 py-1 rounded-md text-xs font-medium transition ${
                      active ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    {p}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Scope</label>
              <select
                value={packType}
                onChange={(e) => setPackType(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                <option value="weekly">Weekly Pack (5-7 Posts)</option>
                <option value="monthly">Monthly Pack (15-20 Posts)</option>
                <option value="single">Single Spotlight Pack</option>
              </select>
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
              placeholder="e.g. Software engineers, engineering managers"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Weekly Theme / Focus</label>
            <input
              type="text"
              placeholder="e.g. Productivity hacks for engineering teams"
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={handleGenerate}
            className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 transition"
          >
            {loading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            {loading ? 'Generating Social Pack...' : `Generate ${packType === 'weekly' ? 'Weekly' : 'Monthly'} Batch`}
          </button>
        </Card>

        {/* Content Stream Display */}
        <Card className="lg:col-span-7 p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-800">
              {packData?.theme ? `Theme: ${packData.theme}` : 'Generated Posts'}
            </span>
            {packData && <Badge variant="indigo">{packData.posts?.length || 0} Posts</Badge>}
          </div>

          {loading ? (
            <LoadingState message="Drafting carousel slides, scripts, and engagement hooks..." />
          ) : packData && packData.posts ? (
            <div className="space-y-4 text-xs">
              {packData.posts.map((post: any, idx: number) => (
                <div key={idx} className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="w-6 h-6 rounded-full bg-slate-900 text-white font-bold text-[11px] flex items-center justify-center">
                        {post.day_number || idx + 1}
                      </span>
                      <strong className="text-slate-900">{post.platform}</strong>
                      <Badge variant="slate">{post.format}</Badge>
                    </div>

                    <button
                      onClick={() => handleCopy(`${post.hook}\n\n${post.caption}`, `p-${idx}`)}
                      className="px-2.5 py-1 bg-white border border-slate-300 hover:bg-slate-100 rounded text-[11px] font-medium text-slate-700 flex items-center gap-1"
                    >
                      {copiedKey === `p-${idx}` ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                      Copy Post
                    </button>
                  </div>

                  <div className="p-2.5 bg-white border border-slate-200 rounded-lg">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block mb-0.5">Opening Hook</span>
                    <p className="font-semibold text-slate-900">{post.hook}</p>
                  </div>

                  {post.carousel_slides && (
                    <div className="p-3 bg-indigo-50/50 border border-indigo-100 rounded-lg space-y-2">
                      <span className="font-semibold text-indigo-900 flex items-center gap-1.5">
                        <Layers className="w-3.5 h-3.5 text-indigo-600" /> Carousel Breakdown ({post.carousel_slides.length} Slides):
                      </span>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {post.carousel_slides.map((s: any, sIdx: number) => (
                          <div key={sIdx} className="p-2 bg-white rounded border border-indigo-100">
                            <span className="font-bold text-indigo-700 text-[10px]">Slide {s.slide || sIdx + 1}: {s.headline}</span>
                            <p className="text-slate-600 text-[11px] mt-0.5">{s.text}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {post.script && (
                    <div className="p-3 bg-amber-50/60 border border-amber-200 rounded-lg space-y-1">
                      <span className="font-semibold text-amber-950 flex items-center gap-1.5">
                        <Video className="w-3.5 h-3.5 text-amber-700" /> Reel / Short Video Script:
                      </span>
                      <pre className="font-sans text-[11px] text-slate-800 whitespace-pre-line leading-relaxed">
                        {post.script}
                      </pre>
                    </div>
                  )}

                  <p className="text-slate-700 whitespace-pre-line bg-white p-3 border border-slate-200 rounded-lg leading-relaxed">
                    {post.caption}
                  </p>

                  {post.hashtags && post.hashtags.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {post.hashtags.map((h: string, hIdx: number) => (
                        <span key={hIdx} className="text-[11px] text-indigo-600 bg-indigo-50 px-2 py-0.5 rounded-full font-medium">
                          #{h.replace(/^#/, '')}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-20 text-slate-400 text-xs space-y-2">
              <Share2 className="w-8 h-8 mx-auto text-slate-300" />
              <p>Configure parameters on the left and generate scheduled multi-format social content batches.</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
