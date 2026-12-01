import React, { useState, useEffect } from 'react';
import {
  FolderOpen,
  Search,
  Filter,
  Trash2,
  Copy,
  Check,
  Download,
  Star,
  ExternalLink,
  Image as ImageIcon,
  FileText,
  Megaphone,
  Share2,
  Mail,
  Rocket,
  RefreshCw,
} from 'lucide-react';
import { Card, Badge, LoadingState, EmptyState } from '../../components/ui/Common';
import { adStudioApi } from '../../services/adStudioApi';

const TYPE_FILTERS = [
  { id: 'all', label: 'All Assets' },
  { id: 'image', label: 'Images' },
  { id: 'blog', label: 'Blogs' },
  { id: 'ad_copy', label: 'Ad Copy' },
  { id: 'social_post', label: 'Social Posts' },
  { id: 'content', label: 'Content Studio' },
  { id: 'creative_prompt', label: 'Ad Creatives' },
];

export function CreativeLibraryTab({ workspaceId }: { workspaceId: number }) {
  const [assets, setAssets] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [selectedType, setSelectedType] = useState('all');
  const [selectedAsset, setSelectedAsset] = useState<any | null>(null);
  const [copied, setCopied] = useState(false);

  const loadAssets = async () => {
    setLoading(true);
    try {
      const res = await adStudioApi.listLibrary(workspaceId, {
        asset_type: selectedType === 'all' ? undefined : selectedType,
        search: search.trim() || undefined,
      });
      setAssets(res.assets || []);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAssets();
  }, [workspaceId, selectedType]);

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this asset from the library?')) return;
    try {
      await adStudioApi.deleteLibraryAsset(id);
      setAssets((prev) => prev.filter((a) => a.id !== id));
      if (selectedAsset?.id === id) setSelectedAsset(null);
    } catch (err: any) {
      alert(err.message || 'Failed to delete asset');
    }
  };

  const handleToggleFavorite = async (asset: any) => {
    try {
      const nextFav = !asset.is_favorite;
      await adStudioApi.updateLibraryAsset(asset.id, { is_favorite: nextFav });
      setAssets((prev) => prev.map((a) => (a.id === asset.id ? { ...a, is_favorite: nextFav } : a)));
      if (selectedAsset?.id === asset.id) {
        setSelectedAsset({ ...selectedAsset, is_favorite: nextFav });
      }
    } catch {
      // ignore
    }
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const getAssetIcon = (type: string) => {
    switch (type) {
      case 'image':
        return <ImageIcon className="w-4 h-4 text-emerald-600" />;
      case 'blog':
        return <FileText className="w-4 h-4 text-indigo-600" />;
      case 'ad_copy':
        return <Megaphone className="w-4 h-4 text-amber-600" />;
      case 'social_post':
        return <Share2 className="w-4 h-4 text-sky-600" />;
      default:
        return <Rocket className="w-4 h-4 text-indigo-600" />;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Creative Library</h2>
          <p className="text-xs text-slate-500">
            Centralized hub for all saved marketing creatives, AI images, ad copy variations, and blogs.
          </p>
        </div>

        <button
          onClick={loadAssets}
          disabled={loading}
          className="px-3 py-1.5 border border-slate-200 bg-white hover:bg-slate-50 rounded-lg text-xs font-medium text-slate-700 flex items-center gap-1.5 shadow-sm"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      {/* Filter and Search Bar */}
      <Card className="p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {TYPE_FILTERS.map((t) => (
            <button
              key={t.id}
              onClick={() => setSelectedType(t.id)}
              className={`px-3 py-1 rounded-md text-xs font-medium transition ${
                selectedType === t.id ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="relative min-w-[220px]">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
          <input
            type="text"
            placeholder="Search creatives & tags..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadAssets()}
            className="w-full pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg"
          />
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Asset Cards Grid */}
        <div className="lg:col-span-7">
          {loading ? (
            <LoadingState message="Loading creative library assets..." />
          ) : assets.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {assets.map((item) => {
                const isSelected = selectedAsset?.id === item.id;
                return (
                  <div
                    key={item.id}
                    onClick={() => setSelectedAsset(item)}
                    className={`p-3.5 rounded-xl border bg-white cursor-pointer transition flex flex-col justify-between space-y-2.5 ${
                      isSelected ? 'border-indigo-600 ring-2 ring-indigo-50 shadow-sm' : 'border-slate-200 hover:border-slate-300'
                    }`}
                  >
                    <div>
                      {item.image_url ? (
                        <div className="w-full h-32 rounded-lg bg-slate-900 mb-2 overflow-hidden flex items-center justify-center">
                          <img
                            src={item.thumbnail_url || item.image_url}
                            alt={item.title}
                            className="w-full h-full object-cover"
                          />
                        </div>
                      ) : null}

                      <div className="flex items-start justify-between gap-1">
                        <div className="flex items-center gap-1.5">
                          {getAssetIcon(item.asset_type)}
                          <p className="font-semibold text-xs text-slate-900 line-clamp-1">{item.title}</p>
                        </div>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleToggleFavorite(item);
                          }}
                          className="p-1 hover:bg-slate-100 rounded text-slate-400"
                        >
                          <Star className={`w-3.5 h-3.5 ${item.is_favorite ? 'fill-amber-400 text-amber-500' : ''}`} />
                        </button>
                      </div>

                      <p className="text-[11px] text-slate-500 mt-1 line-clamp-2">
                        {item.content_text || item.prompt || 'No content preview available'}
                      </p>
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-[10px] text-slate-400">
                      <span>{new Date(item.created_at).toLocaleDateString()}</span>
                      <Badge variant="slate">{item.platform || 'Universal'}</Badge>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <EmptyState
              title="Creative Library Empty"
              description="Save your generated ad copy, blogs, and AI images to manage them all in one place."
            />
          )}
        </div>

        {/* Selected Asset Details Pane */}
        <Card className="lg:col-span-5 p-5 space-y-4 h-fit">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-800">Asset Details</h3>
            {selectedAsset && (
              <button
                onClick={() => handleDelete(selectedAsset.id)}
                className="p-1.5 text-rose-600 hover:bg-rose-50 rounded-lg transition"
                title="Delete Asset"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </div>

          {selectedAsset ? (
            <div className="space-y-3.5 text-xs">
              {selectedAsset.image_url && (
                <div className="w-full rounded-xl overflow-hidden bg-slate-950 border border-slate-200">
                  <img src={selectedAsset.image_url} alt={selectedAsset.title} className="w-full h-auto object-contain" />
                </div>
              )}

              <div>
                <span className="text-[10px] uppercase font-bold text-slate-400 block mb-0.5">Title</span>
                <p className="font-bold text-slate-900 text-sm">{selectedAsset.title}</p>
              </div>

              <div className="grid grid-cols-2 gap-2 p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-slate-600">
                <div>
                  <span className="text-slate-400 block text-[10px]">Type</span>
                  <strong>{selectedAsset.asset_type}</strong>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Platform</span>
                  <strong>{selectedAsset.platform}</strong>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Created</span>
                  <span>{new Date(selectedAsset.created_at).toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-slate-400 block text-[10px]">Model</span>
                  <span>{selectedAsset.model_used || 'Gemini'}</span>
                </div>
              </div>

              {selectedAsset.content_text && (
                <div>
                  <div className="flex justify-between items-center mb-1">
                    <span className="font-semibold text-slate-800">Content Copy:</span>
                    <button
                      onClick={() => handleCopy(selectedAsset.content_text)}
                      className="text-indigo-600 hover:underline flex items-center gap-1 font-medium text-[11px]"
                    >
                      {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />} Copy
                    </button>
                  </div>
                  <pre className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-slate-800 font-sans whitespace-pre-line leading-relaxed max-h-60 overflow-y-auto">
                    {selectedAsset.content_text}
                  </pre>
                </div>
              )}

              {selectedAsset.prompt && (
                <div className="p-2.5 bg-indigo-50/50 border border-indigo-100 rounded-lg">
                  <span className="text-[10px] font-bold text-indigo-700 uppercase block mb-0.5">Prompt Used</span>
                  <p className="text-slate-700 italic">{selectedAsset.prompt}</p>
                </div>
              )}

              {selectedAsset.image_url && (
                <a
                  href={selectedAsset.image_url}
                  download={`creative_${selectedAsset.id}.png`}
                  className="w-full py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-medium rounded-lg text-xs flex items-center justify-center gap-2 transition"
                >
                  <Download className="w-3.5 h-3.5" /> Download Full Asset
                </a>
              )}
            </div>
          ) : (
            <div className="text-center py-24 text-slate-400 text-xs space-y-1">
              <FolderOpen className="w-8 h-8 mx-auto text-slate-300" />
              <p>Select an asset from the list to view its details, prompt, and download options.</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
