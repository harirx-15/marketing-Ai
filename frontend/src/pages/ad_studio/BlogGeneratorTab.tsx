import React, { useState } from 'react';
import {
  BookOpen,
  Sparkles,
  Download,
  Bookmark,
  RefreshCw,
  Copy,
  Check,
  AlertTriangle,
  Eye,
  Edit3,
  List,
  HelpCircle,
  Link2,
  Image,
  Share2,
  FileText,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const BLOG_TYPES = [
  'SEO blog',
  'How-to guide',
  'Industry analysis',
  'Listicle',
  'Comparison article',
  'Case study',
  'Educational article',
  'Product article',
  'Thought leadership',
  'News-style article',
];

const SEARCH_INTENTS = ['Informational', 'Commercial', 'Transactional', 'Navigational'];
const LENGTHS = [
  { id: 'short', label: 'Short (~600-800 words)' },
  { id: 'medium', label: 'Medium (~1200-1500 words)' },
  { id: 'long', label: 'Comprehensive (~1800-2400 words)' },
];

export function BlogGeneratorTab({ workspaceId, textModel }: { workspaceId: number; textModel: string }) {
  const [topic, setTopic] = useState('');
  const [blogTitle, setBlogTitle] = useState('');
  const [brandName, setBrandName] = useState('');
  const [industry, setIndustry] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [primaryKeyword, setPrimaryKeyword] = useState('');
  const [secondaryKeywords, setSecondaryKeywords] = useState('');
  const [searchIntent, setSearchIntent] = useState('Informational');
  const [blogLength, setBlogLength] = useState('medium');
  const [tone, setTone] = useState('Professional');
  const [language, setLanguage] = useState('English');
  const [articleType, setArticleType] = useState('SEO blog');
  const [cta, setCta] = useState('');
  const [referenceUrl, setReferenceUrl] = useState('');
  const [additionalContext, setAdditionalContext] = useState('');

  const [loading, setLoading] = useState(false);
  const [regenLoading, setRegenLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [saved, setSaved] = useState(false);
  const [activeView, setActiveView] = useState<'editor' | 'preview' | 'seo' | 'takeaways' | 'faq'>('editor');

  const [blogData, setBlogData] = useState<any>(null);
  const [contentMarkdown, setContentMarkdown] = useState('');

  const handleGenerate = async () => {
    if (!topic.trim()) {
      setError('Please enter a blog topic.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const kwList = secondaryKeywords
        .split(',')
        .map((k) => k.trim())
        .filter(Boolean);
      const res = await adStudioApi.generateBlog({
        workspace_id: workspaceId,
        topic,
        blog_title: blogTitle,
        brand_name: brandName,
        industry,
        target_audience: targetAudience,
        primary_keyword: primaryKeyword || topic,
        secondary_keywords: kwList,
        search_intent: searchIntent,
        blog_length: blogLength,
        tone,
        language,
        article_type: articleType,
        cta,
        reference_url: referenceUrl,
        additional_context: additionalContext,
        model: textModel,
      });
      setBlogData(res.data);
      setContentMarkdown(res.data.complete_article);
      setActiveView('editor');
    } catch (err: any) {
      setError(err.message || 'Blog generation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleRegenerateSection = async (sectionName: string, specificHeading = '', instructions = '') => {
    if (!blogData) return;
    setRegenLoading(true);
    try {
      const res = await adStudioApi.regenerateBlogSection({
        section_name: sectionName,
        blog_context: {
          topic,
          primary_keyword: primaryKeyword,
          seo_title: blogData.seo_title,
          target_audience: targetAudience,
        },
        specific_heading: specificHeading,
        instructions: instructions,
        model: textModel,
      });
      if (sectionName === 'complete_article' || sectionName === 'article') {
        setContentMarkdown(res.data.regenerated_content);
      } else if (sectionName === 'introduction') {
        setBlogData((prev: any) => ({ ...prev, introduction: res.data.regenerated_content }));
      } else if (sectionName === 'faq') {
        setBlogData((prev: any) => ({ ...prev, faq: res.data.data || res.data.regenerated_content }));
      }
    } catch (err: any) {
      setError(err.message || `Failed to regenerate ${sectionName}`);
    } finally {
      setRegenLoading(false);
    }
  };

  const handleSave = async () => {
    if (!blogData) return;
    try {
      await adStudioApi.saveBlog({
        workspace_id: workspaceId,
        id: blogData.id,
        title: blogData.seo_title || topic,
        brand_name: brandName,
        topic,
        industry,
        target_audience: targetAudience,
        primary_keyword: primaryKeyword || topic,
        secondary_keywords: blogData.secondary_keywords || [],
        search_intent: searchIntent,
        blog_type: articleType,
        article_length: blogLength,
        tone,
        language,
        seo_title: blogData.seo_title,
        meta_description: blogData.meta_description,
        slug: blogData.slug,
        headlines: blogData.alternative_headlines || [],
        outline: blogData.article_outline || [],
        introduction: blogData.introduction,
        content_markdown: contentMarkdown,
        key_takeaways: blogData.key_takeaways || [],
        faq: blogData.faq || [],
        cta: blogData.cta || cta,
        suggested_internal_links: blogData.suggested_internal_links || [],
        featured_image_prompt: blogData.featured_image_prompt,
        social_captions: blogData.social_captions || {},
        fact_checking_notes: blogData.fact_checking_notes || '',
        word_count: contentMarkdown.split(/\s+/).filter(Boolean).length,
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (err: any) {
      setError(err.message || 'Failed to save blog draft.');
    }
  };

  const handleCopyMarkdown = () => {
    navigator.clipboard.writeText(contentMarkdown);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleExport = (format: 'markdown' | 'html') => {
    if (!contentMarkdown) return;
    const blob = new Blob(
      [
        format === 'html'
          ? `<html><head><title>${blogData?.seo_title || topic}</title></head><body>${contentMarkdown.replace(/\n/g, '<br/>')}</body></html>`
          : contentMarkdown,
      ],
      { type: format === 'html' ? 'text/html' : 'text/markdown' }
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${blogData?.slug || 'blog_article'}.${format === 'html' ? 'html' : 'md'}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const wordCount = contentMarkdown ? contentMarkdown.split(/\s+/).filter(Boolean).length : 0;
  const kwMatches =
    primaryKeyword && contentMarkdown
      ? (contentMarkdown.match(new RegExp(primaryKeyword.replace(/[-/\\^$*+?.()|[\]{}]/g, '\\$&'), 'gi')) || []).length
      : 0;
  const kwDensity = wordCount > 0 ? ((kwMatches / wordCount) * 100).toFixed(1) : '0.0';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Blog Generator</h2>
          <p className="text-xs text-slate-500">
            Publish-ready SEO blogs, structured outlines, FAQs, meta tags, and fact-checking safeguards.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Form Inputs */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <BookOpen className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">Article Strategy</h3>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Topic or Working Title *</label>
            <input
              type="text"
              placeholder="e.g. How to Build a Growth Marketing Engine in 2026"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg focus:ring-1 focus:ring-indigo-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
              <input
                type="text"
                placeholder="e.g. MarketingFlow"
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Industry</label>
              <input
                type="text"
                placeholder="e.g. B2B SaaS"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Primary Keyword</label>
              <input
                type="text"
                placeholder="e.g. growth marketing engine"
                value={primaryKeyword}
                onChange={(e) => setPrimaryKeyword(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Search Intent</label>
              <select
                value={searchIntent}
                onChange={(e) => setSearchIntent(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {SEARCH_INTENTS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Secondary Keywords (comma separated)</label>
            <input
              type="text"
              placeholder="e.g. customer acquisition, retention strategies, marketing roi"
              value={secondaryKeywords}
              onChange={(e) => setSecondaryKeywords(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Article Type</label>
              <select
                value={articleType}
                onChange={(e) => setArticleType(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {BLOG_TYPES.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Article Length</label>
              <select
                value={blogLength}
                onChange={(e) => setBlogLength(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
              >
                {LENGTHS.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Tone</label>
              <input
                type="text"
                value={tone}
                onChange={(e) => setTone(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Target Audience</label>
              <input
                type="text"
                placeholder="e.g. CMOs, Marketing Leads"
                value={targetAudience}
                onChange={(e) => setTargetAudience(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Call to Action (CTA)</label>
            <input
              type="text"
              placeholder="e.g. Schedule a 15-minute product tour with our team."
              value={cta}
              onChange={(e) => setCta(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          <div className="text-xs">
            <label className="block font-medium text-slate-700 mb-1">Reference URL or Guidelines (Optional)</label>
            <input
              type="url"
              placeholder="https://example.com/source-reference"
              value={referenceUrl}
              onChange={(e) => setReferenceUrl(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
            />
          </div>

          {error && (
            <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg flex items-start gap-2 text-xs text-rose-800">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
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
            {loading ? 'Generating Article...' : 'Generate Full Blog Article'}
          </button>
        </Card>

        {/* Blog Editor & Interactive Inspector */}
        <Card className="lg:col-span-7 p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-4">
            {/* Top Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => setActiveView('editor')}
                  className={`px-3 py-1 text-xs rounded-lg font-medium transition flex items-center gap-1.5 ${
                    activeView === 'editor' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <Edit3 className="w-3.5 h-3.5" /> Editor
                </button>
                <button
                  onClick={() => setActiveView('seo')}
                  className={`px-3 py-1 text-xs rounded-lg font-medium transition flex items-center gap-1.5 ${
                    activeView === 'seo' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <Eye className="w-3.5 h-3.5" /> SEO &amp; Meta
                </button>
                <button
                  onClick={() => setActiveView('takeaways')}
                  className={`px-3 py-1 text-xs rounded-lg font-medium transition flex items-center gap-1.5 ${
                    activeView === 'takeaways' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <List className="w-3.5 h-3.5" /> Takeaways
                </button>
                <button
                  onClick={() => setActiveView('faq')}
                  className={`px-3 py-1 text-xs rounded-lg font-medium transition flex items-center gap-1.5 ${
                    activeView === 'faq' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <HelpCircle className="w-3.5 h-3.5" /> FAQ
                </button>
              </div>

              {blogData && (
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={handleCopyMarkdown}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600"
                    title="Copy Markdown"
                  >
                    {copied ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={handleSave}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600"
                    title="Save Draft"
                  >
                    {saved ? <Check className="w-4 h-4 text-emerald-600" /> : <Bookmark className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={() => handleExport('markdown')}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600 text-xs font-medium"
                    title="Export Markdown (.md)"
                  >
                    <Download className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleExport('html')}
                    className="p-1.5 hover:bg-slate-100 rounded-md text-slate-600 text-xs font-medium"
                    title="Export HTML (.html)"
                  >
                    <FileText className="w-4 h-4 text-indigo-600" />
                  </button>
                </div>
              )}
            </div>

            {loading ? (
              <LoadingState message="Drafting comprehensive SEO article with Gemini 2.5 Flash..." />
            ) : blogData ? (
              <div>
                {/* Metrics bar */}
                <div className="flex flex-wrap items-center gap-4 p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-600 mb-3">
                  <div>
                    <span className="text-slate-400">Words:</span> <strong>{wordCount}</strong>
                  </div>
                  <div>
                    <span className="text-slate-400">Reading time:</span>{' '}
                    <strong>{Math.max(1, Math.round(wordCount / 220))} min</strong>
                  </div>
                  <div>
                    <span className="text-slate-400">Keyword Density:</span>{' '}
                    <strong>
                      {kwDensity}% ({kwMatches} mentions)
                    </strong>
                  </div>
                  <div>
                    <span className="text-slate-400">Status:</span>{' '}
                    <Badge variant={saved ? 'emerald' : 'indigo'}>{saved ? 'Saved' : 'Draft'}</Badge>
                  </div>
                </div>

                {/* Sub-view Panels */}
                {activeView === 'editor' && (
                  <div className="space-y-3">
                    <div className="p-3 bg-indigo-50/70 border border-indigo-100 rounded-lg flex items-center justify-between">
                      <div>
                        <span className="text-[10px] font-bold text-indigo-700 uppercase">H1 / SEO Title</span>
                        <h4 className="text-sm font-bold text-slate-900">{blogData.seo_title}</h4>
                      </div>
                      <button
                        onClick={() => handleRegenerateSection('complete_article', '', 'Make even more engaging')}
                        disabled={regenLoading}
                        className="text-xs text-indigo-600 hover:text-indigo-800 font-medium inline-flex items-center gap-1"
                      >
                        <RefreshCw className={`w-3 h-3 ${regenLoading ? 'animate-spin' : ''}`} /> Regenerate All
                      </button>
                    </div>

                    <textarea
                      rows={14}
                      value={contentMarkdown}
                      onChange={(e) => setContentMarkdown(e.target.value)}
                      className="w-full p-3 font-mono text-xs border border-slate-300 rounded-lg leading-relaxed text-slate-800 bg-white"
                    />
                  </div>
                )}

                {activeView === 'seo' && (
                  <div className="space-y-4 text-xs">
                    <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-1.5">
                      <span className="text-[10px] uppercase font-bold text-slate-500">Google SERP Preview</span>
                      <p className="text-indigo-700 text-sm font-semibold hover:underline cursor-pointer">
                        {blogData.seo_title}
                      </p>
                      <p className="text-emerald-700 font-mono text-[11px]">https://yourbrand.com/blog/{blogData.slug}</p>
                      <p className="text-slate-600">{blogData.meta_description}</p>
                    </div>

                    {blogData.alternative_headlines && (
                      <div>
                        <span className="font-semibold text-slate-800 block mb-1">Alternative Headlines:</span>
                        <ul className="list-disc list-inside space-y-1 text-slate-600">
                          {blogData.alternative_headlines.map((h: string, idx: number) => (
                            <li key={idx}>{h}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {blogData.featured_image_prompt && (
                      <div className="p-3 bg-indigo-50/50 border border-indigo-100 rounded-lg space-y-1">
                        <span className="font-semibold text-indigo-950 flex items-center gap-1.5">
                          <Image className="w-3.5 h-3.5 text-indigo-600" /> Suggested Featured Image Prompt:
                        </span>
                        <p className="text-slate-700 italic">{blogData.featured_image_prompt}</p>
                      </div>
                    )}

                    {blogData.social_captions && (
                      <div className="space-y-2">
                        <span className="font-semibold text-slate-800 flex items-center gap-1.5">
                          <Share2 className="w-3.5 h-3.5 text-indigo-600" /> Promotional Social Captions:
                        </span>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                          <div className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg">
                            <span className="font-bold text-slate-700 block mb-1">LinkedIn</span>
                            <p className="text-slate-600">{blogData.social_captions.linkedin}</p>
                          </div>
                          <div className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg">
                            <span className="font-bold text-slate-700 block mb-1">X (Twitter)</span>
                            <p className="text-slate-600">{blogData.social_captions.x_twitter}</p>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {activeView === 'takeaways' && (
                  <div className="space-y-3 text-xs">
                    <span className="font-semibold text-slate-800 block">Executive Key Takeaways:</span>
                    <ul className="space-y-1.5">
                      {(blogData.key_takeaways || []).map((t: string, i: number) => (
                        <li key={i} className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-slate-800">
                          &bull; {t}
                        </li>
                      ))}
                    </ul>

                    {blogData.fact_checking_notes && (
                      <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-amber-900 mt-4">
                        <span className="font-bold flex items-center gap-1 mb-1">
                          <AlertTriangle className="w-3.5 h-3.5 text-amber-700" /> Editorial Fact-Checking Notice
                        </span>
                        <p>{blogData.fact_checking_notes}</p>
                      </div>
                    )}
                  </div>
                )}

                {activeView === 'faq' && (
                  <div className="space-y-3 text-xs">
                    <div className="flex justify-between items-center mb-1">
                      <span className="font-semibold text-slate-800">Frequently Asked Questions:</span>
                      <button
                        onClick={() => handleRegenerateSection('faq', '', 'Generate 4 fresh questions')}
                        disabled={regenLoading}
                        className="text-xs text-indigo-600 hover:underline inline-flex items-center gap-1 font-medium"
                      >
                        <RefreshCw className={`w-3 h-3 ${regenLoading ? 'animate-spin' : ''}`} /> Refresh FAQ
                      </button>
                    </div>
                    {(blogData.faq || []).map((f: any, i: number) => (
                      <div key={i} className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-1">
                        <p className="font-bold text-slate-900">Q: {f.question}</p>
                        <p className="text-slate-600">A: {f.answer}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-20 text-slate-400 text-xs space-y-2">
                <BookOpen className="w-8 h-8 mx-auto text-slate-300" />
                <p>Enter a topic and target keyword on the left to generate an SEO-optimized blog article.</p>
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
