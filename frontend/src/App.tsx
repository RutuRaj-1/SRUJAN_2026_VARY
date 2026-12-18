import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "./components/layout/AppLayout";
import { LoadingState } from "./components/ui/LoadingState";
import { SessionProvider } from "./state/SessionContext";

const LanguageSelectPage = lazy(() =>
  import("./pages/LanguageSelect/LanguageSelectPage").then((m) => ({
    default: m.LanguageSelectPage,
  }))
);
const NeedIntakePage = lazy(() =>
  import("./pages/NeedIntake/NeedIntakePage").then((m) => ({
    default: m.NeedIntakePage,
  }))
);
const EligibilityPage = lazy(() =>
  import("./pages/Eligibility/EligibilityPage").then((m) => ({
    default: m.EligibilityPage,
  }))
);
const SchemeDetailPage = lazy(() =>
  import("./pages/SchemeDetail/SchemeDetailPage").then((m) => ({
    default: m.SchemeDetailPage,
  }))
);
const ApplicationGuidePage = lazy(() =>
  import("./pages/ApplicationGuide/ApplicationGuidePage").then((m) => ({
    default: m.ApplicationGuidePage,
  }))
);
const DocumentResolutionPage = lazy(() =>
  import("./pages/DocumentResolution/DocumentResolutionPage").then((m) => ({
    default: m.DocumentResolutionPage,
  }))
);
const ReadinessReviewPage = lazy(() =>
  import("./pages/ReadinessReview/ReadinessReviewPage").then((m) => ({
    default: m.ReadinessReviewPage,
  }))
);
const FollowUpPage = lazy(() =>
  import("./pages/FollowUp/FollowUpPage").then((m) => ({
    default: m.FollowUpPage,
  }))
);

export function AppRoutes() {
  return (
    <AppLayout>
      <Suspense fallback={<LoadingState label="Loading stage..." />}>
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
      </Suspense>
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
