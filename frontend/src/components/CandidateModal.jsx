import { useState } from "react";
import { AlertTriangle, FileText, Loader2, RefreshCw, X } from "lucide-react";
import SkillBadgeList from "./SkillBadgeList.jsx";

export default function CandidateModal({
  resume,
  isLoading,
  isReparsing,
  onReparse,
  onClose,
}) {
  const [showRawText, setShowRawText] = useState(false);

  if (!resume && !isLoading) return null;

  return (
    <div className="modal-backdrop" onClick={onClose} role="dialog" aria-modal="true">
      <div className="modal-panel" onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <div>
            <h2 style={{ margin: 0, fontSize: "1.15rem" }}>
              {isLoading
                ? "Loading candidate profile..."
                : resume.candidate_name || resume.original_filename}
            </h2>
            {!isLoading && (
              <p style={{ margin: "2px 0 0", fontSize: "0.82rem", color: "#64748b" }}>
                {resume.original_filename} · {resume.file_extension.toUpperCase()}
              </p>
            )}
          </div>
          <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
            {!isLoading && resume && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => onReparse(resume.id)}
                disabled={isReparsing}
              >
                <RefreshCw size={14} className={isReparsing ? "spin" : ""} />
                {isReparsing ? "Re-parsing..." : "Re-parse"}
              </button>
            )}
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onClose}
              aria-label="Close candidate details"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="modal-body">
          {isLoading ? (
            <div className="empty-state">
              <Loader2 size={28} className="spin" />
              <p>Fetching parsed candidate details...</p>
            </div>
          ) : (
            <>
              {resume.parse_warnings?.length > 0 && (
                <div className="alert alert-warning" style={{ marginTop: 0 }}>
                  <AlertTriangle size={18} style={{ flexShrink: 0 }} />
                  <div>
                    <strong>Parsing Notices:</strong> {resume.parse_warnings.join(" ")}
                  </div>
                </div>
              )}

              <div>
                <h4 className="detail-section-title">Contact & Summary</h4>
                <div className="card" style={{ padding: "14px", background: "#f8fafc" }}>
                  <div><strong>Email:</strong> {resume.email || "Not detected"}</div>
                  <div><strong>Phone:</strong> {resume.phone || "Not detected"}</div>
                  <div>
                    <strong>Estimated Experience:</strong>{" "}
                    {resume.estimated_experience_years != null
                      ? `${resume.estimated_experience_years} years`
                      : "Not detected"}
                  </div>
                </div>
              </div>

              <div>
                <h4 className="detail-section-title">
                  Detected Skills ({resume.skills?.length || 0})
                </h4>
                <SkillBadgeList skills={resume.skills} />
              </div>

              {resume.recommended_skills?.length > 0 && (
                <div>
                  <h4 className="detail-section-title">
                    Complementary / Missing Domain Skills
                  </h4>
                  <SkillBadgeList
                    skills={resume.recommended_skills}
                    variant="recommended"
                  />
                </div>
              )}

              <div>
                <h4 className="detail-section-title">Education</h4>
                {resume.education?.length > 0 ? (
                  <ul className="detail-list">
                    {resume.education.map((entry, idx) => (
                      <li key={idx}>{entry}</li>
                    ))}
                  </ul>
                ) : (
                  <p style={{ margin: 0, color: "#64748b", fontSize: "0.88rem" }}>
                    No education entries extracted.
                  </p>
                )}
              </div>

              <div>
                <h4 className="detail-section-title">Experience</h4>
                {resume.experience?.length > 0 ? (
                  <ul className="detail-list">
                    {resume.experience.map((entry, idx) => (
                      <li key={idx}>{entry}</li>
                    ))}
                  </ul>
                ) : (
                  <p style={{ margin: 0, color: "#64748b", fontSize: "0.88rem" }}>
                    No experience section extracted.
                  </p>
                )}
              </div>

              <div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setShowRawText((prev) => !prev)}
                >
                  <FileText size={14} />
                  {showRawText ? "Hide Extracted Text" : "Show Extracted Raw Text"}
                </button>
                {showRawText && (
                  <pre className="raw-text-box" style={{ marginTop: "10px" }}>
                    {resume.raw_text || "No raw text was extracted from this file."}
                  </pre>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
