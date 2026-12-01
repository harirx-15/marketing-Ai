const CURRENCY_SYMBOLS: Record<string, string> = {
  INR: '₹',
  USD: '$',
  EUR: '€',
  GBP: '£',
};

export function formatCurrency(value: number, currency = 'INR'): string {
  const sym = CURRENCY_SYMBOLS[currency.toUpperCase()] || `${currency} `;
  return `${sym}${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}

export function formatMetricValue(
  value: number,
  format: 'currency' | 'percent' | 'number' | 'multiplier' | string,
  currency = 'INR'
): string {
  if (format === 'currency') return formatCurrency(value, currency);
  if (format === 'percent') return `${Number(value).toFixed(2)}%`;
  if (format === 'multiplier') return `${Number(value).toFixed(2)}x`;
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const CATEGORY_LABELS: Record<string, string> = {
  digital_advertising: 'Digital Advertising',
  crm_leads: 'CRM & Lead Generation',
  email_marketing: 'Email Marketing',
  ecommerce_sales: 'E-commerce & Sales',
  social_media: 'Social Media Marketing',
  website_analytics: 'Website Analytics',
  customer_feedback: 'Customer Research & Feedback',
  marketing_budget_roi: 'Marketing Budget & ROI',
  general_marketing: 'General Marketing Dataset',
};
