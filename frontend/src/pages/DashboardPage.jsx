import {
  AlertCircle,
  ArrowRight,
  Briefcase,
  CheckCircle2,
  FileCheck2,
  Sparkles,
  Trophy,
  UploadCloud,
  Users,
} from "lucide-react";
import CandidateCard from "../components/CandidateCard.jsx";

export default function DashboardPage({
  stats,
  resumes,
  matchScoresByResumeId = {},
  isLoading,
  error,
  onNavigate,
  onOpenJobMatch,
  onInspectResume,
  onDeleteResume,
  deletingId,
}) {
  if (error) {
    return (
      <div className="alert alert-error" role="alert">
        <AlertCircle size={18} />
        <span>{error}</span>
      </div>
    );
  }

  const totalResumes = stats?.total_resumes ?? resumes.length;
  const parsedResumes = stats?.parsed_resumes ?? 0;
  const totalJobs = stats?.total_jobs ?? 0;
  const topSkills = stats?.top_skills ?? [];
  const hasMatches = (stats?.total_matches_run ?? 0) > 0;
  const topCandidate = stats?.top_candidate ?? null;
  const recentMatches = stats?.recent_matches ?? [];

  return (
    <div>
      <section className="kpi-grid">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Uploaded Resumes</span>
            <div className="kpi-icon">
              <Users size={18} />
            </div>
          </div>
          <div className="kpi-value">{isLoading ? "—" : totalResumes}</div>
          <div className="kpi-hint">PDF and DOCX files in repository</div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Analyzed Candidates</span>
            <div className="kpi-icon">
              <FileCheck2 size={18} />
            </div>
          </div>
          <div className="kpi-value">{isLoading ? "—" : parsedResumes}</div>
          <div className="kpi-hint">Text, profile & skills extracted</div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Jobs Evaluated</span>
            <div className="kpi-icon">
              <Briefcase size={18} />
            </div>
          </div>
          <div className="kpi-value">{isLoading ? "—" : totalJobs}</div>
          <div className="kpi-hint">
            {topSkills.length} top taxonomy skill(s) indexed
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Average Match Score</span>
            <div className="kpi-icon">
              <Sparkles size={18} />
            </div>
          </div>
          <div className="kpi-value">
            {isLoading
              ? "—"
              : hasMatches
              ? `${stats.average_match_percentage}%`
              : "No Runs"}
          </div>
          <div className="kpi-hint">
            {hasMatches
              ? `Across ${stats.total_matches_run} candidate evaluation(s)`
              : "Run Job Matching to score candidates"}
          </div>
        </div>
      </section>

      {(topCandidate || recentMatches.length > 0) && (
        <section className="dashboard-split" style={{ marginBottom: "24px" }}>
          {topCandidate && (
            <div className="card">
              <div className="section-header" style={{ marginBottom: "10px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  <Trophy size={18} color="#d97706" />
                  <h2 className="section-title">Top Matched Candidate</h2>
                </div>
                <span className="tier-pill tier-high">
                  {topCandidate.match_percentage.toFixed(1)}% Match
                </span>
              </div>
              <p style={{ margin: "0 0 4px", fontWeight: 700, fontSize: "1.05rem" }}>
                {topCandidate.candidate_name || topCandidate.original_filename}
              </p>
              <p style={{ margin: "0 0 12px", fontSize: "0.85rem", color: "#475569" }}>
                {topCandidate.explanation}
              </p>
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onInspectResume(topCandidate.resume_id)}
                >
                  Inspect Profile
                </button>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => onNavigate("matching")}
                >
                  Open Job Matching
                  <ArrowRight size={14} />
                </button>
              </div>
            </div>
          )}

          {recentMatches.length > 0 && (
            <div className="card">
              <div className="section-header" style={{ marginBottom: "10px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  <CheckCircle2 size={18} color="#4f46e5" />
                  <h2 className="section-title">Recent Matching Activity</h2>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onNavigate("matching")}
                >
                  New Match
                </button>
              </div>
              <div className="activity-list">
                {recentMatches.map((item) => (
                  <button
                    key={item.job_id}
                    type="button"
                    className="activity-row"
                    onClick={() => onOpenJobMatch(item.job_id)}
                  >
                    <div>
                      <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>
                        {item.job_title}
                      </div>
                      <div style={{ fontSize: "0.78rem", color: "#64748b" }}>
                        {item.candidates_evaluated} candidate(s) evaluated
                      </div>
                    </div>
                    <span className="tier-pill tier-high">
                      Top: {item.top_score.toFixed(1)}%
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {topSkills.length > 0 && (
        <section className="card" style={{ marginBottom: "24px" }}>
          <div className="section-header">
            <h2 className="section-title">Most Common Skills in Candidate Pool</h2>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onNavigate("matching")}
            >
              <Sparkles size={14} />
              Match Against a Job
            </button>
          </div>
          <div className="skills-wrap">
            {topSkills.map((item) => (
              <span key={item.skill} className="skill-pill">
                {item.skill} · {item.count}
              </span>
            ))}
          </div>
        </section>
      )}

      <section>
        <div className="section-header">
          <h2 className="section-title">Recent Uploaded Candidates</h2>
          {resumes.length > 0 && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigate("candidates")}
            >
              View All ({resumes.length})
            </button>
          )}
        </div>

        {isLoading ? (
          <div className="card empty-state">Loading candidate profiles...</div>
        ) : resumes.length === 0 ? (
          <div className="card empty-state">
            <p style={{ margin: "0 0 14px", fontSize: "1rem", fontWeight: 600 }}>
              No resumes uploaded yet
            </p>
            <p style={{ margin: "0 0 18px", fontSize: "0.88rem" }}>
              Upload PDF or DOCX resumes to automatically extract candidate profiles, detect
              skills, and rank applicants against job descriptions.
            </p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onNavigate("upload")}
            >
              <UploadCloud size={16} />
              Upload First Resume
            </button>
          </div>
        ) : (
          <div className="cards-grid">
            {resumes.slice(0, 6).map((resume) => (
              <CandidateCard
                key={resume.id}
                resume={resume}
                matchPercentage={matchScoresByResumeId[resume.id] ?? null}
                onInspect={onInspectResume}
                onDelete={onDeleteResume}
                deletingId={deletingId}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
