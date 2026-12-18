import { Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "./components/layout/AppLayout";
import { ApplicationGuidePage } from "./pages/ApplicationGuide/ApplicationGuidePage";
import { DocumentResolutionPage } from "./pages/DocumentResolution/DocumentResolutionPage";
import { EligibilityPage } from "./pages/Eligibility/EligibilityPage";
import { FollowUpPage } from "./pages/FollowUp/FollowUpPage";
import { LanguageSelectPage } from "./pages/LanguageSelect/LanguageSelectPage";
import { NeedIntakePage } from "./pages/NeedIntake/NeedIntakePage";
import { ReadinessReviewPage } from "./pages/ReadinessReview/ReadinessReviewPage";
import { SchemeDetailPage } from "./pages/SchemeDetail/SchemeDetailPage";
import { SessionProvider } from "./state/SessionContext";

export function AppRoutes() {
  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={<LanguageSelectPage />} />
        <Route path="/need" element={<NeedIntakePage />} />
        <Route path="/eligibility" element={<EligibilityPage />} />
        <Route path="/schemes" element={<SchemeDetailPage />} />
        <Route path="/apply" element={<ApplicationGuidePage />} />
        <Route path="/documents" element={<DocumentResolutionPage />} />
        <Route path="/review" element={<ReadinessReviewPage />} />
        <Route path="/follow-up" element={<FollowUpPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}

export default function App() {
  return (
    <SessionProvider>
      <AppRoutes />
    </SessionProvider>
  );
}
