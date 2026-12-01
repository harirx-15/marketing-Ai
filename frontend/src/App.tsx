import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { AppLayout } from './layouts/AppLayout';
import { HomePage } from './pages/HomePage';
import { WorkspacesPage } from './pages/WorkspacesPage';
import { DataLabPage } from './pages/DataLabPage';
import { AiAnalystPage } from './pages/AiAnalystPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { ForecastingPage } from './pages/ForecastingPage';
import { SegmentationPage } from './pages/SegmentationPage';
import { LeadIntelligencePage } from './pages/LeadIntelligencePage';
import { CampaignIntelligencePage } from './pages/CampaignIntelligencePage';
import { AutomationStudioPage } from './pages/AutomationStudioPage';
import { CommunicationHubPage } from './pages/communication/CommunicationHubPage';
import { AdStudioHubPage } from './pages/ad_studio/AdStudioHubPage';
import { LeadRescuePage } from './pages/LeadRescuePage';
import { ScenarioSimulatorPage } from './pages/ScenarioSimulatorPage';
import { ReportGeneratorPage } from './pages/ReportGeneratorPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/workspaces" element={<WorkspacesPage />} />
            <Route path="/data-lab" element={<DataLabPage />} />
            <Route path="/ai-analyst" element={<AiAnalystPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route path="/forecasting" element={<ForecastingPage />} />
            <Route path="/segmentation" element={<SegmentationPage />} />
            <Route path="/lead-intelligence" element={<LeadIntelligencePage />} />
            <Route path="/campaign-intelligence" element={<CampaignIntelligencePage />} />
            <Route path="/automation" element={<AutomationStudioPage />} />
            <Route path="/communication" element={<CommunicationHubPage />} />
            <Route path="/ad-studio" element={<AdStudioHubPage />} />
            <Route path="/lead-rescue" element={<LeadRescuePage />} />
            <Route path="/simulator" element={<ScenarioSimulatorPage />} />
            <Route path="/reports" element={<ReportGeneratorPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
}

export default App;
