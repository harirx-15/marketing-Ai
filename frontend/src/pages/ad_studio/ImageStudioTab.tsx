import React, { useState } from 'react';
import {
  Image as ImageIcon,
  Sparkles,
  Download,
  Bookmark,
  RefreshCw,
  Sliders,
  Upload,
  AlertCircle,
  Check,
  Wand2,
  Maximize2,
  Copy,
} from 'lucide-react';
import { Card, Badge, LoadingState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const ASPECT_RATIOS = [
  { value: '1:1', label: '1:1 — Square (Instagram / Facebook Feed)' },
  { value: '4:5', label: '4:5 — Portrait (Instagram Feed / Mobile Ads)' },
  { value: '9:16', label: '9:16 — Story / Reels / TikTok' },
  { value: '16:9', label: '16:9 — Landscape (YouTube / Display Banner)' },
  { value: '3:2', label: '3:2 — Standard Landscape' },
];

const VISUAL_STYLES = [
  'Photorealistic',
  'Product photography',
  'Cinematic',
  'Minimalist',
  'Modern',
  'Luxury',
  'Corporate',
  'Editorial',
  '3D render',
  'Illustration',
  'Anime',
  'Vintage',
  'Bold typography',
  'Indian commercial advertising style',
];

const EDIT_PRESETS = [
  'Change the background to a sleek modern minimalist studio',
  'Make the lighting warmer and add a luxurious gold ambient glow',
  'Add an Indian festive Diwali theme with warm marigold accents',
  'Improve lighting and give it crisp commercial product photography focus',
  'Adapt the composition into an Instagram Story aesthetic with negative space',
];

export function ImageStudioTab({ workspaceId, imageModel }: { workspaceId: number; imageModel: string }) {
  const [activeSubTab, setActiveSubTab] = useState<'generate' | 'edit'>('generate');

  // Generation inputs
  const [prompt, setPrompt] = useState('');
  const [brandName, setBrandName] = useState('');
  const [productService, setProductService] = useState('');
  const [campaignObjective, setCampaignObjective] = useState('');
  const [targetAudience, setTargetAudience] = useState('');
  const [platform, setPlatform] = useState('Instagram');
  const [aspectRatio, setAspectRatio] = useState('1:1');
  const [visualStyle, setVisualStyle] = useState('Photorealistic');
  const [colorPalette, setColorPalette] = useState('');
  const [textToInclude, setTextToInclude] = useState('');
  const [ctaText, setCtaText] = useState('');
  const [numImages, setNumImages] = useState(1);
  const [additionalInstructions, setAdditionalInstructions] = useState('');

  // Edit inputs
  const [editInstructions, setEditInstructions] = useState('');
  const [selectedAssetId, setSelectedAssetId] = useState<number | null>(null);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [uploadPreview, setUploadPreview] = useState<string | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [generatedImages, setGeneratedImages] = useState<any[]>([]);
  const [savedIds, setSavedIds] = useState<number[]>([]);

  const handleGenerateImages = async () => {
    if (!prompt.trim() && !productService.trim()) {
      setError('Please provide an image prompt or product name.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await adStudioApi.generateImages({
        workspace_id: workspaceId,
        prompt: prompt || `Commercial ad for ${productService} by ${brandName}`,
        brand_name: brandName,
        product_service: productService,
        campaign_objective: campaignObjective,
        target_audience: targetAudience,
        platform,
        aspect_ratio: aspectRatio,
        visual_style: visualStyle,
        color_palette: colorPalette,
        text_to_include: textToInclude,
        cta_text: ctaText,
        additional_instructions: additionalInstructions,
        number_of_images: numImages,
        model: imageModel,
      });
      setGeneratedImages(res.images);
    } catch (err: any) {
      setError(err.message || 'Image generation failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const f = e.target.files[0];
      setUploadedFile(f);
      setSelectedAssetId(null);
      setUploadPreview(URL.createObjectURL(f));
    }
  };

  const handleEditImage = async () => {
    if (!editInstructions.trim()) {
      setError('Please specify edit instructions for the AI.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      if (uploadedFile) {
        const fd = new FormData();
        fd.append('workspace_id', String(workspaceId));
        fd.append('edit_instructions', editInstructions);
        fd.append('aspect_ratio', aspectRatio);
        fd.append('visual_style', visualStyle);
        fd.append('model', imageModel);
        fd.append('file', uploadedFile);
        const res = await adStudioApi.uploadAndEditImage(fd);
        setGeneratedImages([res.image, ...generatedImages]);
      } else if (selectedAssetId) {
        const res = await adStudioApi.editImage({
          workspace_id: workspaceId,
          source_asset_id: selectedAssetId,
          edit_instructions: editInstructions,
          aspect_ratio: aspectRatio,
          visual_style: visualStyle,
          model: imageModel,
        });
        setGeneratedImages([res.image, ...generatedImages]);
      } else {
        setError('Please either upload an image or select a generated creative to edit.');
      }
    } catch (err: any) {
      setError(err.message || 'AI Image editing failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSaveToLibrary = async (img: any) => {
    try {
      await adStudioApi.saveLibraryAsset({
        workspace_id: workspaceId,
        id: img.id,
        title: img.title || `${brandName || 'Ad'} Creative`,
        brand_name: brandName,
        product_service: productService,
        asset_type: 'image',
        platform,
        image_url: img.image_url,
        thumbnail_url: img.thumbnail_url,
        aspect_ratio: img.aspect_ratio || aspectRatio,
        visual_style: img.visual_style || visualStyle,
        model_used: imageModel,
        tags: 'generated, ai_image',
      });
      setSavedIds((prev) => [...prev, img.id]);
    } catch (err: any) {
      setError(err.message || 'Failed to save to Creative Library.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">AI Image Studio</h2>
          <p className="text-xs text-slate-500">
            High-conversion advertising graphics and image editing via Cloudflare Workers AI (FLUX.1 / SDXL) &amp; Google Imagen 3.
          </p>
        </div>

        <div className="flex bg-slate-100 p-1 rounded-lg">
          <button
            onClick={() => setActiveSubTab('generate')}
            className={`px-3 py-1 text-xs font-medium rounded-md transition ${
              activeSubTab === 'generate' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
            }`}
          >
            Generate New Images
          </button>
          <button
            onClick={() => setActiveSubTab('edit')}
            className={`px-3 py-1 text-xs font-medium rounded-md transition ${
              activeSubTab === 'edit' ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600'
            }`}
          >
            AI Image Editing
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Controls Form */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center gap-2 pb-2 border-b border-slate-100">
            <ImageIcon className="w-4 h-4 text-indigo-600" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">
              {activeSubTab === 'generate' ? 'Creative Visual Directives' : 'AI Edit Parameters'}
            </h3>
          </div>

          {activeSubTab === 'generate' ? (
            <div className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-slate-700 mb-1">Visual Prompt *</label>
                <textarea
                  rows={3}
                  placeholder="e.g. Minimalist luxury perfume bottle on marble pedestal with soft golden backlight and clean botanical reflections"
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg focus:ring-1 focus:ring-indigo-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Brand Name</label>
                  <input
                    type="text"
                    placeholder="e.g. Lumina Fragrance"
                    value={brandName}
                    onChange={(e) => setBrandName(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Product</label>
                  <input
                    type="text"
                    placeholder="e.g. Eau De Parfum"
                    value={productService}
                    onChange={(e) => setProductService(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Aspect Ratio</label>
                  <select
                    value={aspectRatio}
                    onChange={(e) => setAspectRatio(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    {ASPECT_RATIOS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Visual Style</label>
                  <select
                    value={visualStyle}
                    onChange={(e) => setVisualStyle(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    {VISUAL_STYLES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Color Palette</label>
                  <input
                    type="text"
                    placeholder="e.g. Warm amber, gold, deep navy"
                    value={colorPalette}
                    onChange={(e) => setColorPalette(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Variations</label>
                  <select
                    value={numImages}
                    onChange={(e) => setNumImages(Number(e.target.value))}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    <option value={1}>1 Creative</option>
                    <option value={2}>2 Variations</option>
                    <option value={4}>4 Variations</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">Platform Goal</label>
                <input
                  type="text"
                  placeholder="e.g. Instagram Sponsored Story ad"
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>

              <button
                type="button"
                disabled={loading}
                onClick={handleGenerateImages}
                className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 transition"
              >
                {loading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                {loading
                  ? imageModel.startsWith('@cf/')
                    ? 'Synthesizing with Cloudflare Workers AI...'
                    : 'Synthesizing with Imagen 3...'
                  : `Generate ${numImages} Creative${numImages > 1 ? 's' : ''}`}
              </button>
            </div>
          ) : (
            /* AI Image Editing Form */
            <div className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-slate-700 mb-1">1. Choose Image to Edit</label>
                <div className="border-2 border-dashed border-slate-300 rounded-lg p-3 text-center hover:bg-slate-50 cursor-pointer">
                  <input type="file" accept="image/*" onChange={handleFileChange} className="hidden" id="image-upload" />
                  <label htmlFor="image-upload" className="cursor-pointer block space-y-1">
                    {uploadPreview ? (
                      <div className="relative inline-block">
                        <img src={uploadPreview} alt="Upload preview" className="w-24 h-24 object-cover rounded-lg mx-auto border" />
                        <span className="text-[10px] text-indigo-600 block mt-1">Click to replace</span>
                      </div>
                    ) : (
                      <>
                        <Upload className="w-6 h-6 mx-auto text-slate-400" />
                        <span className="text-slate-600 font-medium block">Upload an image file (PNG/JPEG)</span>
                        <span className="text-[10px] text-slate-400">or click a generated creative on the right</span>
                      </>
                    )}
                  </label>
                </div>
              </div>

              <div>
                <label className="block font-medium text-slate-700 mb-1">2. AI Edit Instructions *</label>
                <textarea
                  rows={3}
                  placeholder="e.g. Change background to a sunlit beach, make the bottle glow with warm sunlight, and adapt to high-fashion look"
                  value={editInstructions}
                  onChange={(e) => setEditInstructions(e.target.value)}
                  className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg"
                />
              </div>

              <div>
                <span className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Quick Presets</span>
                <div className="flex flex-wrap gap-1">
                  {EDIT_PRESETS.map((p, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => setEditInstructions(p)}
                      className="px-2 py-0.5 bg-slate-100 hover:bg-slate-200 rounded text-[10px] text-slate-700"
                    >
                      {p.slice(0, 30)}...
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Target Aspect Ratio</label>
                  <select
                    value={aspectRatio}
                    onChange={(e) => setAspectRatio(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    {ASPECT_RATIOS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Visual Style</label>
                  <select
                    value={visualStyle}
                    onChange={(e) => setVisualStyle(e.target.value)}
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg bg-white"
                  >
                    {VISUAL_STYLES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="button"
                disabled={loading}
                onClick={handleEditImage}
                className="w-full py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 shadow-sm disabled:opacity-50 transition"
              >
                {loading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5" />}
                {loading ? 'Re-rendering Image...' : 'Apply AI Edit'}
              </button>
            </div>
          )}

          {error && (
            <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg flex items-start gap-2 text-xs text-rose-800">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}
        </Card>

        {/* Gallery / Results Display */}
        <Card className="lg:col-span-7 p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-800">
                Generated Creatives Gallery
              </span>
              {generatedImages.length > 0 && <Badge variant="indigo">{generatedImages.length} Creatives</Badge>}
            </div>
          </div>

          {loading ? (
            <LoadingState
              message={
                imageModel.startsWith('@cf/')
                  ? `Generating commercial visual via Cloudflare Workers AI (${imageModel})...`
                  : 'Generating high-definition commercial visual via Imagen 3...'
              }
            />
          ) : generatedImages.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {generatedImages.map((img: any, idx: number) => {
                const isSelected = selectedAssetId === img.id;
                const isSaved = savedIds.includes(img.id);
                return (
                  <div
                    key={img.id || idx}
                    onClick={() => setSelectedAssetId(img.id)}
                    className={`group relative rounded-xl border overflow-hidden bg-slate-900 transition cursor-pointer ${
                      isSelected ? 'ring-2 ring-indigo-600 border-indigo-600' : 'border-slate-200 hover:border-indigo-300'
                    }`}
                  >
                    <div className="aspect-square w-full overflow-hidden flex items-center justify-center bg-slate-950">
                      <img
                        src={img.image_url}
                        alt={img.title || `Creative ${idx + 1}`}
                        className="w-full h-full object-cover group-hover:scale-105 transition duration-300"
                      />
                    </div>

                    {/* Overlay controls */}
                    <div className="p-3 bg-white border-t border-slate-100 space-y-2">
                      <div className="flex items-start justify-between gap-1">
                        <div>
                          <p className="text-xs font-semibold text-slate-900 line-clamp-1">{img.title || `Asset #${img.id}`}</p>
                          <span className="text-[10px] text-slate-400">
                            {img.aspect_ratio} &bull; {img.visual_style || 'Photorealistic'}
                          </span>
                        </div>
                        <Badge variant="slate">{img.model_used?.split('-')[0] || 'Imagen 3'}</Badge>
                      </div>

                      <div className="flex items-center justify-between pt-1 border-t border-slate-100">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleSaveToLibrary(img);
                          }}
                          className="px-2.5 py-1 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded text-[11px] font-medium text-slate-700 flex items-center gap-1"
                        >
                          {isSaved ? <Check className="w-3 h-3 text-emerald-600" /> : <Bookmark className="w-3 h-3" />}
                          {isSaved ? 'Saved' : 'Save'}
                        </button>

                        <a
                          href={img.image_url}
                          download={`creative_${img.id || idx}.png`}
                          onClick={(e) => e.stopPropagation()}
                          className="px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded text-[11px] font-medium flex items-center gap-1"
                        >
                          <Download className="w-3 h-3" /> Download
                        </a>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="text-center py-24 text-slate-400 text-xs space-y-2">
              <ImageIcon className="w-10 h-10 mx-auto text-slate-300" />
              <p className="max-w-xs mx-auto">
                No creatives generated in this session yet. Provide a prompt on the left and click <strong>Generate</strong> to create images.
              </p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
