import { useState } from "react";
import {
  AlertCircle,
  Briefcase,
  History,
  Loader2,
  Sparkles,
  Trash2,
} from "lucide-react";
import RankingTable from "../components/RankingTable.jsx";
import SkillBadgeList from "../components/SkillBadgeList.jsx";

export default function MatchingPage({
  jobs = [],
  matchResult,
  isMatching,
  matchError,
  resumeCount,
  onRunMatch,
  onLoadSavedJob,
  onDeleteJob,
  onInspectCandidate,
  onNavigate,
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [validationError, setValidationError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    setValidationError("");

    if (!description.trim()) {
      setValidationError("Please enter or paste a job description before matching candidates.");
      return;
    }

    await onRunMatch({
      title: title.trim() || "Target Role",
      description: description.trim(),
    });
  };

  const handleSelectSavedJob = async (job) => {
    setValidationError("");
    setTitle(job.title || "");
    setDescription(job.description || "");
    await onLoadSavedJob(job.id);
  };

  const activeError = validationError || matchError;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "22px" }}>
      <section className="card">
        <div className="section-header">
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <div className="kpi-icon">
              <Briefcase size={18} />
            </div>
            <div>
              <h2 className="section-title">Analyze Job Description</h2>
              <p className="page-subtitle">
                Compare {resumeCount} uploaded candidate resume(s) against role requirements
              </p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="match-form">
          <div className="form-group">
            <label htmlFor="job-title-input" className="form-label">
              Job Title
            </label>
            <input
              id="job-title-input"
              type="text"
              className="text-input text-input-plain"
              placeholder="e.g., Senior Python & AI Backend Engineer"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label htmlFor="job-description-input" className="form-label">
              Job Description <span style={{ color: "#dc2626" }}>*</span>
            </label>
            <textarea
              id="job-description-input"
              className="text-area"
              rows={6}
              placeholder="Paste the full job requirements, responsibilities, and required technical skills..."
              value={description}
              onChange={(e) => {
                setDescription(e.target.value);
                if (validationError) setValidationError("");
              }}
            />
          </div>

          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isMatching}
            >
              {isMatching ? (
                <>
                  <Loader2 size={16} className="spin" />
                  Matching & Ranking...
                </>
              ) : (
                <>
                  <Sparkles size={16} />
                  Match Candidates
                </>
              )}
            </button>

            {(title || description) && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setTitle("");
                  setDescription("");
                  setValidationError("");
                }}
                disabled={isMatching}
              >
                Clear
              </button>
            )}

            {resumeCount === 0 && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => onNavigate("upload")}
              >
                Upload Resumes First
              </button>
            )}
          </div>
        </form>

        {activeError && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={18} style={{ flexShrink: 0 }} />
            <span>{activeError}</span>
          </div>
        )}
      </section>

      {jobs.length > 0 && (
        <section className="card">
          <div className="section-header" style={{ marginBottom: "10px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <History size={16} color="#4f46e5" />
              <h3 className="section-title" style={{ fontSize: "0.95rem" }}>
                Recent Job Evaluations ({jobs.length})
              </h3>
            </div>
          </div>
          <div className="saved-jobs-row">
            {jobs.map((job) => {
              const isSelected = matchResult?.job?.id === job.id;
              return (
                <div
                  key={job.id}
                  className={`saved-job-chip ${isSelected ? "active" : ""}`}
                >
                  <button
                    type="button"
                    className="saved-job-btn"
                    onClick={() => handleSelectSavedJob(job)}
                  >
                    <span>{job.title}</span>
                    <span className="saved-job-count">
                      {job.required_skills?.length || 0} skills
                    </span>
                  </button>
                  <button
                    type="button"
                    className="saved-job-delete"
                    onClick={() => onDeleteJob(job.id)}
                    aria-label={`Delete job ${job.title}`}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {matchResult && (
        <section style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div className="card">
            <div className="section-header">
              <div>
                <h2 className="section-title">
                  Results for: {matchResult.job.title}
                </h2>
                <p className="page-subtitle">
                  {matchResult.message} · Weights: Skill Coverage{" "}
                  {Math.round((matchResult.scoring_weights?.skill_match ?? 0) * 100)}% / Text
                  Similarity{" "}
                  {Math.round((matchResult.scoring_weights?.text_similarity ?? 0) * 100)}%
                </p>
              </div>
              <span className="badge badge-neutral">
                {matchResult.total_candidates} Candidate(s) Ranked
              </span>
            </div>

            <div>
              <h4 className="detail-section-title">Extracted Required Job Skills</h4>
              <SkillBadgeList
                skills={matchResult.job.required_skills}
                emptyLabel="No standardized skills extracted — ranked by full-text TF-IDF similarity"
              />
            </div>
          </div>

          <RankingTable
            rankings={matchResult.rankings}
            onInspectCandidate={onInspectCandidate}
          />
        </section>
      )}
    </div>
  );
}
