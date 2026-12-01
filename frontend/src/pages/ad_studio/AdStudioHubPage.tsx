import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  BookOpen,
  Megaphone,
  Image as ImageIcon,
  Rocket,
  Share2,
  FolderOpen,
  Calendar,
  Layers,
  Palette,
  KeyRound,
  ExternalLink,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { Card, Badge } from '../../components/ui/Common';
import { adStudioApi, CreativeStudioModelsResponse } from '../../services/adStudioApi';

import { ContentStudioTab } from './ContentStudioTab';
import { BlogGeneratorTab } from './BlogGeneratorTab';
import { AdCopyGeneratorTab } from './AdCopyGeneratorTab';
import { ImageStudioTab } from './ImageStudioTab';
import { CreativeDesignTab } from './CreativeDesignTab';
import { CampaignInAClickTab } from './CampaignInAClickTab';
import { SocialMediaTab } from './SocialMediaTab';
import { CreativeLibraryTab } from './CreativeLibraryTab';
import { ContentCalendarTab } from './ContentCalendarTab';

type SubmoduleTab =
  | 'content'
  | 'blog'
  | 'ad_copy'
  | 'image_studio'
  | 'creative_design'
  | 'campaign'
  | 'social'
  | 'library'
  | 'calendar';

export function AdStudioHubPage() {
  const { activeWorkspace } = useApp();
  const [activeTab, setActiveTab] = useState<SubmoduleTab>('content');
  const [modelsData, setModelsData] = useState<CreativeStudioModelsResponse | null>(null);

  const [selectedTextModel, setSelectedTextModel] = useState<string>('gemini-2.5-flash');
  const [selectedImageModel, setSelectedImageModel] = useState<string>('@cf/black-forest-labs/flux-1-schnell');

  useEffect(() => {
    adStudioApi
      .getModels()
      .then((data) => {
        setModelsData(data);
        if (data.default_text_model) setSelectedTextModel(data.default_text_model);
        if (data.default_image_model) setSelectedImageModel(data.default_image_model);
      })
      .catch(() => {
        // fallback defaults
      });
  }, []);

  const workspaceId = activeWorkspace?.id || 1;

  const SUBMODULES: { id: SubmoduleTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: 'content', label: 'Content Studio', icon: Sparkles },
    { id: 'blog', label: 'Blog Generator', icon: BookOpen },
    { id: 'ad_copy', label: 'Ad Copy Generator', icon: Megaphone },
    { id: 'image_studio', label: 'AI Image Studio', icon: ImageIcon },
    { id: 'creative_design', label: 'Ad Creative Studio', icon: Palette },
    { id: 'campaign', label: 'Campaign-in-a-Click', icon: Rocket },
    { id: 'social', label: 'Social Media Suite', icon: Share2 },
    { id: 'library', label: 'Creative Library', icon: FolderOpen },
    { id: 'calendar', label: 'Content Calendar', icon: Calendar },
  ];

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-600 text-white flex items-center justify-center shadow-sm">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">AI Ad Studio &amp; Creative Suite</h1>
              <p className="text-xs text-slate-500">
                End-to-end intelligent ad copywriting, SEO blogs, Google Imagen visuals, and campaign management.
              </p>
            </div>
          </div>
        </div>

        {/* Model and Key Status Controls */}
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200">
            <span className="text-slate-500 font-medium">Text Model:</span>
            <select
              value={selectedTextModel}
              onChange={(e) => setSelectedTextModel(e.target.value)}
              className="bg-transparent font-semibold text-slate-800 outline-none cursor-pointer"
            >
              {(modelsData?.text_models || [{ id: 'gemini-2.5-flash', label: 'Gemini 2.5 Flash' }]).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200">
            <span className="text-slate-500 font-medium">Image Model:</span>
            <select
              value={selectedImageModel}
              onChange={(e) => setSelectedImageModel(e.target.value)}
              className="bg-transparent font-semibold text-slate-800 outline-none cursor-pointer"
            >
              {(modelsData?.image_models || [
                { id: '@cf/black-forest-labs/flux-1-schnell', label: 'Cloudflare FLUX.1 Schnell' },
                { id: 'imagen-3.0-generate-002', label: 'Google Imagen 3' },
              ]).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>

          <Badge variant={modelsData?.api_key_configured ? 'emerald' : 'amber'}>
            {modelsData?.api_key_configured ? 'Gemini Text Ready' : 'Configure Gemini Key'}
          </Badge>

          <Badge
            variant={
              modelsData?.cloudflare_configured && modelsData?.cloudflare_account_id_configured
                ? 'emerald'
                : modelsData?.cloudflare_configured
                ? 'amber'
                : 'slate'
            }
          >
            {modelsData?.cloudflare_configured && modelsData?.cloudflare_account_id_configured
              ? 'Cloudflare Images Ready'
              : modelsData?.cloudflare_configured
              ? 'Cloudflare Token Saved (Add Account ID)'
              : 'Cloudflare Not Configured'}
          </Badge>
        </div>
      </div>

      {/* Submodule Navigation Bar */}
      <div className="flex overflow-x-auto gap-1.5 p-1.5 bg-slate-100/80 rounded-xl border border-slate-200 scrollbar-none">
        {SUBMODULES.map((sub) => {
          const Icon = sub.icon;
          const isActive = activeTab === sub.id;
          return (
            <button
              key={sub.id}
              onClick={() => setActiveTab(sub.id)}
              className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold whitespace-nowrap transition-all ${
                isActive
                  ? 'bg-white text-indigo-700 shadow-sm border border-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-white/50'
              }`}
            >
              <Icon className={`w-4 h-4 ${isActive ? 'text-indigo-600' : 'text-slate-400'}`} />
              {sub.label}
            </button>
          );
        })}
      </div>

      {/* Active Submodule Workspace */}
      <div>
        {activeTab === 'content' && <ContentStudioTab workspaceId={workspaceId} textModel={selectedTextModel} />}
        {activeTab === 'blog' && <BlogGeneratorTab workspaceId={workspaceId} textModel={selectedTextModel} />}
        {activeTab === 'ad_copy' && <AdCopyGeneratorTab workspaceId={workspaceId} textModel={selectedTextModel} />}
        {activeTab === 'image_studio' && <ImageStudioTab workspaceId={workspaceId} imageModel={selectedImageModel} />}
        {activeTab === 'creative_design' && (
          <CreativeDesignTab workspaceId={workspaceId} textModel={selectedTextModel} imageModel={selectedImageModel} />
        )}
        {activeTab === 'campaign' && <CampaignInAClickTab workspaceId={workspaceId} textModel={selectedTextModel} />}
        {activeTab === 'social' && <SocialMediaTab workspaceId={workspaceId} textModel={selectedTextModel} />}
        {activeTab === 'library' && <CreativeLibraryTab workspaceId={workspaceId} />}
        {activeTab === 'calendar' && <ContentCalendarTab workspaceId={workspaceId} />}
      </div>
    </div>
  );
}
