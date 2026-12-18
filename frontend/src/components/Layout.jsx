import { useState } from "react";
import {
  BrainCircuit,
  Briefcase,
  LayoutDashboard,
  LogOut,
  Menu,
  RefreshCw,
  UploadCloud,
  Users,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "upload", label: "Resume Upload", icon: UploadCloud },
  { id: "candidates", label: "Candidates", icon: Users },
  { id: "matching", label: "Job Matching", icon: Briefcase },
];

const PAGE_TITLES = {
  dashboard: {
    title: "Recruitment Overview",
    subtitle: "Monitor parsed candidate profiles, detected skills, and job matching activity.",
  },
  upload: {
    title: "Resume Upload & Parsing",
    subtitle: "Upload single or multiple PDF and DOCX resumes for automatic NLP extraction.",
  },
  candidates: {
    title: "Candidate Repository",
    subtitle: "Inspect extracted contact details, education, experience, and technical skills.",
  },
  matching: {
    title: "Job Matching & Candidate Ranking",
    subtitle: "Compare candidate skills against job descriptions and rank top applicants.",
  },
};

export default function Layout({
  activeTab,
  onNavigate,
  backendHealth,
  candidateCount,
  onRefresh,
  isRefreshing,
  user,
  onLogout,
  isLoggingOut,
  children,
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const pageMeta = PAGE_TITLES[activeTab] || PAGE_TITLES.dashboard;

  const handleNavClick = (tabId) => {
    onNavigate(tabId);
    setMobileMenuOpen(false);
  };

  return (
    <div className="app-shell">
      <div
        className={`sidebar-overlay ${mobileMenuOpen ? "open" : ""}`}
        onClick={() => setMobileMenuOpen(false)}
      />

      <aside className={`sidebar ${mobileMenuOpen ? "open" : ""}`}>
        <div className="brand-block">
          <div className="brand-icon">
            <BrainCircuit size={22} />
          </div>
          <div>
            <p className="brand-title">NEXUS AI</p>
            <p className="brand-subtitle">Talent Intelligence</p>
          </div>
          <button
            type="button"
            className="mobile-menu-btn"
            style={{ marginLeft: "auto", background: "transparent", color: "#fff", borderColor: "rgba(255,255,255,0.2)" }}
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="nav-list" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${isActive ? "active" : ""}`}
                onClick={() => handleNavClick(item.id)}
              >
                <Icon size={18} />
                <span>{item.label}</span>
                {item.id === "candidates" && (
                  <span className="nav-badge">{candidateCount}</span>
                )}
                {item.badge && <span className="nav-badge">{item.badge}</span>}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="status-pill" title="FastAPI Backend Status">
            <span
              className={`status-dot ${
                backendHealth.online === true
                  ? "online"
                  : backendHealth.online === false
                  ? "offline"
                  : ""
              }`}
            />
            <span>
              {backendHealth.online === true
                ? "API Connected"
                : backendHealth.online === false
                ? "API Offline"
                : "Checking API..."}
            </span>
          </div>

          {user && (
            <div className="sidebar-user-card">
              <div className="sidebar-user-meta">
                <div className="sidebar-user-name">
                  {user.user_metadata?.full_name || "Authenticated User"}
                </div>
                <div className="sidebar-user-email" title={user.email}>
                  {user.email}
                </div>
              </div>
              <button
                type="button"
                className="sidebar-logout-btn"
                onClick={onLogout}
                disabled={isLoggingOut}
                title="Sign out"
              >
                <LogOut size={15} />
                <span>{isLoggingOut ? "Signing out..." : "Sign Out"}</span>
              </button>
            </div>
          )}
        </div>
      </aside>

      <div className="main-wrapper">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={20} />
            </button>
            <div>
              <h1 className="page-title">{pageMeta.title}</h1>
              <p className="page-subtitle">{pageMeta.subtitle}</p>
            </div>
          </div>

          <div className="topbar-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onRefresh}
              disabled={isRefreshing}
            >
              <RefreshCw size={15} className={isRefreshing ? "spin" : ""} />
              Refresh
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onNavigate("upload")}
            >
              <UploadCloud size={15} />
              Upload Resumes
            </button>
            {user && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={onLogout}
                disabled={isLoggingOut}
              >
                <LogOut size={15} />
                {isLoggingOut ? "Signing out..." : "Logout"}
              </button>
            )}
          </div>
        </header>

        <main className="content-area">{children}</main>
      </div>
    </div>
  );
}
