const API_BASE = '/api/ad-studio';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options?.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export interface ModelOption {
  id: string;
  label: string;
  is_default?: boolean;
}

export interface CreativeStudioModelsResponse {
  api_key_configured: boolean;
  api_key_source: string;
  cloudflare_configured?: boolean;
  cloudflare_account_id_configured?: boolean;
  image_provider_ready?: boolean;
  text_models: ModelOption[];
  image_models: ModelOption[];
  default_text_model: string;
  default_image_model: string;
  supported_aspect_ratios: { value: string; label: string }[];
  visual_styles: string[];
}

export const adStudioApi = {
  getModels: () => request<CreativeStudioModelsResponse>('/models'),

  // Content Studio
  generateContent: (body: any) =>
    request<{ success: boolean; data: any }>('/content/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  transformContent: (body: any) =>
    request<{ success: boolean; data: any }>('/content/transform', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Blog Generator
  generateBlog: (body: any) =>
    request<{ success: boolean; data: any }>('/blog/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  regenerateBlogSection: (body: any) =>
    request<{ success: boolean; data: any }>('/blog/regenerate-section', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  saveBlog: (body: any) =>
    request<{ success: boolean; id: number; message: string }>('/blog/save', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  listBlogs: (workspaceId: number) =>
    request<{ blogs: any[] }>(`/blog?workspace_id=${workspaceId}`),

  getBlog: (blogId: number) =>
    request<any>(`/blog/${blogId}`),

  deleteBlog: (blogId: number) =>
    request<{ success: boolean; message: string }>(`/blog/${blogId}`, {
      method: 'DELETE',
    }),

  // Ad Copy
  generateAdCopy: (body: any) =>
    request<{ success: boolean; data: any }>('/ad-copy/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  generateAdCopyAB: (body: any) =>
    request<{ success: boolean; data: any }>('/ad-copy/ab-testing', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  saveAdCopy: (body: any) =>
    request<{ success: boolean; id: number; message: string }>('/ad-copy/save', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  listAdCopy: (workspaceId: number) =>
    request<{ groups: any[] }>(`/ad-copy?workspace_id=${workspaceId}`),

  deleteAdCopy: (id: number) =>
    request<{ success: boolean; message: string }>(`/ad-copy/${id}`, {
      method: 'DELETE',
    }),

  // AI Images
  generateImages: (body: any) =>
    request<{ success: boolean; images: any[] }>('/images/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  editImage: (body: any) =>
    request<{ success: boolean; image: any }>('/images/edit', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  uploadAndEditImage: (formData: FormData) =>
    request<{ success: boolean; image: any }>('/images/upload-and-edit', {
      method: 'POST',
      body: formData,
    }),

  // Creative Concept
  generateCreativeConcept: (body: any) =>
    request<{ success: boolean; concept: any }>('/creative-concept/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Campaign-in-a-Click
  generateCampaign: (body: any) =>
    request<{ success: boolean; campaign: any }>('/campaign/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  regenerateCampaignElement: (body: any) =>
    request<{ success: boolean; data: any }>('/campaign/regenerate-element', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  saveCampaign: (body: any) =>
    request<{ success: boolean; id: number; message: string }>('/campaign/save', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  listCampaigns: (workspaceId: number) =>
    request<{ campaigns: any[] }>(`/campaigns?workspace_id=${workspaceId}`),

  getCampaign: (id: number) =>
    request<any>(`/campaigns/${id}`),

  deleteCampaign: (id: number) =>
    request<{ success: boolean; message: string }>(`/campaigns/${id}`, {
      method: 'DELETE',
    }),

  // Social Media Pack
  generateSocialPack: (body: any) =>
    request<{ success: boolean; pack: any }>('/social/generate', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Creative Library
  listLibrary: (workspaceId: number, params?: { asset_type?: string; platform?: string; search?: string; favorite_only?: boolean }) => {
    const q = new URLSearchParams({ workspace_id: String(workspaceId) });
    if (params?.asset_type) q.set('asset_type', params.asset_type);
    if (params?.platform) q.set('platform', params.platform);
    if (params?.search) q.set('search', params.search);
    if (params?.favorite_only) q.set('favorite_only', 'true');
    return request<{ assets: any[] }>(`/library?${q.toString()}`);
  },

  saveLibraryAsset: (body: any) =>
    request<{ success: boolean; id: number; message: string }>('/library', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  updateLibraryAsset: (id: number, updates: any) =>
    request<{ success: boolean; message: string }>(`/library/${id}`, {
      method: 'PUT',
      body: JSON.stringify(updates),
    }),

  deleteLibraryAsset: (id: number) =>
    request<{ success: boolean; message: string }>(`/library/${id}`, {
      method: 'DELETE',
    }),

  // Content Calendar
  listCalendar: (workspaceId: number, startDate?: string, endDate?: string) => {
    const q = new URLSearchParams({ workspace_id: String(workspaceId) });
    if (startDate) q.set('start_date', startDate);
    if (endDate) q.set('end_date', endDate);
    return request<{ items: any[] }>(`/calendar?${q.toString()}`);
  },

  saveCalendarItem: (body: any) =>
    request<{ success: boolean; id: number; message: string }>('/calendar', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  updateCalendarItem: (id: number, updates: any) =>
    request<{ success: boolean; message: string }>(`/calendar/${id}`, {
      method: 'PUT',
      body: JSON.stringify(updates),
    }),

  deleteCalendarItem: (id: number) =>
    request<{ success: boolean; message: string }>(`/calendar/${id}`, {
      method: 'DELETE',
    }),
};
