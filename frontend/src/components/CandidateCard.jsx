import {
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  Eye,
  Mail,
  Phone,
  Sparkles,
  Trash2,
} from "lucide-react";
import SkillBadgeList from "./SkillBadgeList.jsx";

function getInitials(name, filename) {
  const source = name || filename || "C";
  const parts = source.trim().split(/\s+/);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(kb / 1024).toFixed(2)} MB`;
}

export default function CandidateCard({
  resume,
  matchPercentage = null,
  onInspect,
  onDelete,
  deletingId,
}) {
  const displayName = resume.candidate_name || "Unnamed Candidate";
  const isParsed = resume.parse_status === "parsed";
  const scoreTone =
    matchPercentage == null
      ? null
      : matchPercentage >= 75
      ? "high"
      : matchPercentage >= 45
      ? "medium"
      : "low";

  return (
    <article className="card candidate-card">
      <div className="candidate-top">
        <div className="candidate-identity">
          <div className="avatar-circle">
            {getInitials(resume.candidate_name, resume.original_filename)}
          </div>
          <div style={{ minWidth: 0 }}>
            <h3 className="candidate-name" title={displayName}>
              {displayName}
            </h3>
            <p className="candidate-filename" title={resume.original_filename}>
              {resume.original_filename} · {formatBytes(resume.file_size_bytes)}
            </p>
          </div>
        </div>

        {matchPercentage != null ? (
          <span className={`tier-pill tier-${scoreTone}`}>
            <Sparkles size={12} />
            {matchPercentage.toFixed(1)}% Match
          </span>
        ) : (
          <span
            className="match-placeholder-pill"
            title="Run a job match on the Job Matching page to score this candidate"
          >
            <Sparkles size={12} />
            Not Ranked
          </span>
        )}
      </div>

      <div className="candidate-meta">
        <div className="meta-row">
          <Mail size={14} />
          <span>{resume.email || "Email not detected"}</span>
        </div>
        <div className="meta-row">
          <Phone size={14} />
          <span>{resume.phone || "Phone not detected"}</span>
        </div>
        <div className="meta-row">
          <Briefcase size={14} />
          <span>
            {resume.estimated_experience_years != null
              ? `${resume.estimated_experience_years} yrs estimated experience`
              : `${resume.experience?.length || 0} experience line(s) extracted`}
          </span>
        </div>
      </div>

      <div>
        <SkillBadgeList skills={resume.skills} limit={6} />
      </div>

      <div className="candidate-footer">
        <span className={`badge ${isParsed ? "badge-success" : "badge-warning"}`}>
          {isParsed ? <CheckCircle2 size={12} /> : <AlertTriangle size={12} />}
          {isParsed ? "Parsed" : "Parsed w/ Warnings"}
        </span>

        <div style={{ display: "flex", gap: "6px", alignItems: "center" }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onInspect(resume.id)}
          >
            <Eye size={14} />
            Details
          </button>
          <button
            type="button"
            className="btn btn-danger-ghost btn-sm"
            onClick={() => onDelete(resume.id, resume.original_filename)}
            disabled={deletingId === resume.id}
            aria-label={`Delete ${resume.original_filename}`}
          >
            <Trash2 size={14} />
          </button>
        </div>
      </div>
    </article>
  );
}
