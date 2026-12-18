import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import {
  deleteJob,
  getJobRankings,
  listJobs,
  matchCandidates,
} from "./api/matchApi.js";
import {
  checkHealth,
  deleteResume,
  getDashboardStats,
  getResumeDetail,
  listResumes,
  reparseResume,
} from "./api/resumesApi.js";
import CandidateModal from "./components/CandidateModal.jsx";
import ConfirmModal from "./components/ConfirmModal.jsx";
import Layout from "./components/Layout.jsx";
import { useAuth } from "./context/AuthContext.jsx";
import CandidatesPage from "./pages/CandidatesPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import MatchingPage from "./pages/MatchingPage.jsx";
import SignupPage from "./pages/SignupPage.jsx";
import UploadPage from "./pages/UploadPage.jsx";

export default function App() {
  const { session, user, authLoading, authError, signOut } = useAuth();
  const [authView, setAuthView] = useState("login");
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [activeTab, setActiveTab] = useState("dashboard");
  const [backendHealth, setBackendHealth] = useState({ online: null, detail: "" });
  const [resumes, setResumes] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [stats, setStats] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [deletingId, setDeletingId] = useState(null);
  const [pendingDelete, setPendingDelete] = useState(null);

  const [modalResume, setModalResume] = useState(null);
  const [modalLoading, setModalLoading] = useState(false);
  const [isReparsing, setIsReparsing] = useState(false);

  const [matchResult, setMatchResult] = useState(null);
  const [isMatching, setIsMatching] = useState(false);
  const [matchError, setMatchError] = useState("");

  const loadWorkspaceData = useCallback(async () => {
    setIsLoading(true);
    setLoadError("");
    try {
      const [healthData, resumesData, statsData, jobsData] = await Promise.all([
        checkHealth(),
        listResumes(),
        getDashboardStats(),
        listJobs(),
      ]);
      setBackendHealth({ online: healthData.status === "ok", detail: healthData.database });
      setResumes(resumesData.resumes || []);
      setStats(statsData);
      setJobs(jobsData.jobs || []);
    } catch (err) {
      setBackendHealth({ online: false, detail: err.message });
      setLoadError(
        err.message || "Unable to reach the FastAPI backend. Ensure uvicorn is running on port 8000."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (session) {
      loadWorkspaceData();
    } else {
      setResumes([]);
      setJobs([]);
      setStats(null);
      setMatchResult(null);
      setModalResume(null);
      setIsLoading(false);
    }
  }, [session, loadWorkspaceData]);

  const matchScoresByResumeId = useMemo(() => {
    const map = {};
    for (const item of matchResult?.rankings || []) {
      map[item.resume_id] = item.match_percentage;
    }
    return map;
  }, [matchResult]);

  const handleLogout = async () => {
    setIsLoggingOut(true);
    setActionError("");
    try {
      await signOut();
      setActiveTab("dashboard");
      setAuthView("login");
    } catch (err) {
      setActionError(err.message || "Failed to sign out.");
    } finally {
      setIsLoggingOut(false);
    }
  };

  const handleInspectResume = async (resumeId) => {
    setActionError("");
    setModalLoading(true);
    setModalResume(null);
    try {
      const detail = await getResumeDetail(resumeId);
      setModalResume(detail);
    } catch (err) {
      setActionError(err.message || "Failed to load candidate details.");
    } finally {
      setModalLoading(false);
    }
  };

  const handleReparseResume = async (resumeId) => {
    setIsReparsing(true);
    setActionError("");
    try {
      const updated = await reparseResume(resumeId);
      setModalResume(updated);
      await loadWorkspaceData();
    } catch (err) {
      setActionError(err.message || "Failed to re-parse resume.");
    } finally {
      setIsReparsing(false);
    }
  };

  const requestDeleteResume = (resumeId, filename) => {
    setPendingDelete({ id: resumeId, filename });
  };

  const confirmDeleteResume = async () => {
    if (!pendingDelete) return;
    const { id: resumeId, filename } = pendingDelete;
    setDeletingId(resumeId);
    setActionError("");
    try {
      await deleteResume(resumeId);
      if (modalResume?.id === resumeId) {
        setModalResume(null);
      }
      if (matchResult?.rankings) {
        setMatchResult((prev) =>
          prev
            ? {
                ...prev,
                rankings: prev.rankings.filter((item) => item.resume_id !== resumeId),
              }
            : null
        );
      }
      setPendingDelete(null);
      await loadWorkspaceData();
    } catch (err) {
      setActionError(err.message || `Failed to delete ${filename}.`);
    } finally {
      setDeletingId(null);
    }
  };

  const handleRunMatch = async ({ title, description }) => {
    setIsMatching(true);
    setMatchError("");
    try {
      const result = await matchCandidates({ title, description, save_job: true });
      setMatchResult(result);
      await loadWorkspaceData();
    } catch (err) {
      setMatchError(err.message || "Failed to evaluate job match.");
    } finally {
      setIsMatching(false);
    }
  };

  const handleLoadSavedJob = async (jobId) => {
    setIsMatching(true);
    setMatchError("");
    try {
      const result = await getJobRankings(jobId);
      setMatchResult(result);
      setActiveTab("matching");
    } catch (err) {
      setMatchError(err.message || "Failed to load saved job rankings.");
    } finally {
      setIsMatching(false);
    }
  };

  const handleDeleteJob = async (jobId) => {
    setActionError("");
    try {
      await deleteJob(jobId);
      if (matchResult?.job?.id === jobId) {
        setMatchResult(null);
      }
      await loadWorkspaceData();
    } catch (err) {
      setActionError(err.message || "Failed to delete job.");
    }
  };

  if (authLoading) {
    return (
      <div className="auth-shell">
        <div className="auth-card card" style={{ textAlign: "center", padding: "40px 28px" }}>
          <Loader2 size={32} className="spin" style={{ color: "var(--brand-primary)", marginBottom: "12px" }} />
          <p style={{ margin: 0, fontWeight: 600 }}>Restoring your session...</p>
        </div>
      </div>
    );
  }

  if (!session) {
    return authView === "signup" ? (
      <SignupPage onSwitchToLogin={() => setAuthView("login")} />
    ) : (
      <LoginPage onSwitchToSignup={() => setAuthView("signup")} />
    );
  }

  return (
    <Layout
      activeTab={activeTab}
      onNavigate={setActiveTab}
      backendHealth={backendHealth}
      candidateCount={resumes.length}
      onRefresh={loadWorkspaceData}
      isRefreshing={isLoading}
      user={user}
      onLogout={handleLogout}
      isLoggingOut={isLoggingOut}
    >
      {(actionError || authError) && (
        <div className="alert alert-error" style={{ marginTop: 0, marginBottom: "18px" }}>
          <AlertCircle size={18} />
          <span>{actionError || authError}</span>
        </div>
      )}

      {activeTab === "dashboard" && (
        <DashboardPage
          stats={stats}
          resumes={resumes}
          matchScoresByResumeId={matchScoresByResumeId}
          isLoading={isLoading}
          error={loadError}
          onNavigate={setActiveTab}
          onOpenJobMatch={handleLoadSavedJob}
          onInspectResume={handleInspectResume}
          onDeleteResume={requestDeleteResume}
          deletingId={deletingId}
        />
      )}

      {activeTab === "upload" && (
        <UploadPage
          resumes={resumes}
          onUploadComplete={loadWorkspaceData}
          onInspectResume={handleInspectResume}
          onDeleteResume={requestDeleteResume}
          deletingId={deletingId}
        />
      )}

      {activeTab === "candidates" && (
        <CandidatesPage
          resumes={resumes}
          matchScoresByResumeId={matchScoresByResumeId}
          isLoading={isLoading}
          onNavigate={setActiveTab}
          onInspectResume={handleInspectResume}
          onDeleteResume={requestDeleteResume}
          deletingId={deletingId}
        />
      )}

      {activeTab === "matching" && (
        <MatchingPage
          jobs={jobs}
          matchResult={matchResult}
          isMatching={isMatching}
          matchError={matchError}
          resumeCount={resumes.length}
          onRunMatch={handleRunMatch}
          onLoadSavedJob={handleLoadSavedJob}
          onDeleteJob={handleDeleteJob}
          onInspectCandidate={handleInspectResume}
          onNavigate={setActiveTab}
        />
      )}

      <CandidateModal
        resume={modalResume}
        isLoading={modalLoading}
        isReparsing={isReparsing}
        onReparse={handleReparseResume}
        onClose={() => {
          setModalResume(null);
          setModalLoading(false);
        }}
      />

      <ConfirmModal
        isOpen={Boolean(pendingDelete)}
        title="Delete Resume?"
        message={
          pendingDelete
            ? `Are you sure you want to permanently remove "${pendingDelete.filename}" and its parsed candidate profile?`
            : ""
        }
        confirmLabel="Delete Resume"
        isConfirming={Boolean(pendingDelete && deletingId === pendingDelete.id)}
        onConfirm={confirmDeleteResume}
        onCancel={() => setPendingDelete(null)}
      />
    </Layout>
  );
}
