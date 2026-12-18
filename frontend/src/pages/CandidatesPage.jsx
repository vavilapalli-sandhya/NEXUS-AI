import { useMemo, useState } from "react";
import { Eye, LayoutGrid, Search, Table2, Trash2, UploadCloud } from "lucide-react";
import CandidateCard from "../components/CandidateCard.jsx";
import SkillBadgeList from "../components/SkillBadgeList.jsx";

export default function CandidatesPage({
  resumes,
  matchScoresByResumeId = {},
  isLoading,
  onNavigate,
  onInspectResume,
  onDeleteResume,
  deletingId,
}) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [viewMode, setViewMode] = useState("cards");

  const filteredResumes = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return resumes.filter((resume) => {
      if (statusFilter !== "all" && resume.parse_status !== statusFilter) {
        return false;
      }
      if (!needle) return true;

      const haystack = [
        resume.candidate_name || "",
        resume.original_filename || "",
        resume.email || "",
        ...(resume.skills || []),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(needle);
    });
  }, [resumes, query, statusFilter]);

  return (
    <div>
      <div className="toolbar">
        <div className="search-input-wrap">
          <Search size={16} className="search-input-icon" />
          <input
            type="text"
            className="text-input"
            placeholder="Search by candidate name, email, filename, or skill..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        <select
          className="btn btn-secondary"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by parse status"
        >
          <option value="all">All Statuses ({resumes.length})</option>
          <option value="parsed">Parsed</option>
          <option value="warning">With Warnings</option>
        </select>

        <div className="view-toggle" role="group" aria-label="Candidate layout mode">
          <button
            type="button"
            className={`view-toggle-btn ${viewMode === "cards" ? "active" : ""}`}
            onClick={() => setViewMode("cards")}
          >
            <LayoutGrid size={15} />
            Cards
          </button>
          <button
            type="button"
            className={`view-toggle-btn ${viewMode === "table" ? "active" : ""}`}
            onClick={() => setViewMode("table")}
          >
            <Table2 size={15} />
            Table
          </button>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          onClick={() => onNavigate("upload")}
        >
          <UploadCloud size={16} />
          Add Resumes
        </button>
      </div>

      {isLoading ? (
        <div className="card empty-state">Loading candidates...</div>
      ) : filteredResumes.length === 0 ? (
        <div className="card empty-state">
          <p style={{ margin: "0 0 10px", fontWeight: 600 }}>
            {resumes.length === 0
              ? "No candidates in the repository yet"
              : "No candidates match your search filter"}
          </p>
          {query || statusFilter !== "all" ? (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setQuery("");
                setStatusFilter("all");
              }}
            >
              Clear Filters
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => onNavigate("upload")}
            >
              Upload Resumes
            </button>
          )}
        </div>
      ) : viewMode === "cards" ? (
        <div className="cards-grid">
          {filteredResumes.map((resume) => (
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
      ) : (
        <div className="card table-card">
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Email</th>
                  <th>Resume File</th>
                  <th>Extracted Skills</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredResumes.map((resume) => (
                  <tr key={resume.id}>
                    <td>
                      <div className="table-primary-text">
                        {resume.candidate_name || "Unnamed Candidate"}
                      </div>
                      {resume.estimated_experience_years != null && (
                        <div className="table-secondary-text">
                          {resume.estimated_experience_years} yrs exp
                        </div>
                      )}
                    </td>
                    <td>{resume.email || "—"}</td>
                    <td>{resume.original_filename}</td>
                    <td style={{ minWidth: "220px" }}>
                      <SkillBadgeList skills={resume.skills} limit={5} />
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          resume.parse_status === "parsed"
                            ? "badge-success"
                            : "badge-warning"
                        }`}
                      >
                        {resume.parse_status === "parsed" ? "Parsed" : "Warnings"}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: "6px" }}>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onInspectResume(resume.id)}
                        >
                          <Eye size={14} />
                          Details
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger-ghost btn-sm"
                          onClick={() =>
                            onDeleteResume(resume.id, resume.original_filename)
                          }
                          disabled={deletingId === resume.id}
                          aria-label={`Delete ${resume.original_filename}`}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
