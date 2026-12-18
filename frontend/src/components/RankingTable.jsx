import { Eye, Trophy } from "lucide-react";
import SkillBadgeList from "./SkillBadgeList.jsx";

function getScoreTier(score) {
  if (score >= 75) return { label: "Strong Fit", tone: "high" };
  if (score >= 45) return { label: "Moderate Fit", tone: "medium" };
  return { label: "Low Fit", tone: "low" };
}

export default function RankingTable({ rankings = [], onInspectCandidate }) {
  if (!rankings || rankings.length === 0) {
    return (
      <div className="card empty-state">
        No candidate resumes available to rank. Upload resumes first to compare against this job.
      </div>
    );
  }

  return (
    <div className="card table-card">
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Rank</th>
              <th>Candidate</th>
              <th>Match Score</th>
              <th>Matched Skills</th>
              <th>Missing Skills</th>
              <th>Explanation</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {rankings.map((item) => {
              const tier = getScoreTier(item.match_percentage);
              return (
                <tr key={item.resume_id}>
                  <td>
                    <span className={`rank-badge ${item.rank === 1 ? "top" : ""}`}>
                      {item.rank === 1 && <Trophy size={13} />}#{item.rank}
                    </span>
                  </td>
                  <td>
                    <div className="table-primary-text">
                      {item.candidate_name || "Unnamed Candidate"}
                    </div>
                    <div className="table-secondary-text">{item.original_filename}</div>
                    {item.email && (
                      <div className="table-secondary-text">{item.email}</div>
                    )}
                  </td>
                  <td style={{ minWidth: "165px" }}>
                    <div className="score-cell-top">
                      <span className={`score-value score-${tier.tone}`}>
                        {item.match_percentage.toFixed(1)}%
                      </span>
                      <span className={`tier-pill tier-${tier.tone}`}>{tier.label}</span>
                    </div>
                    <div className="score-bar-track" aria-hidden="true">
                      <div
                        className={`score-bar-fill score-fill-${tier.tone}`}
                        style={{ width: `${Math.min(100, Math.max(0, item.match_percentage))}%` }}
                      />
                    </div>
                    <div className="table-secondary-text" style={{ marginTop: "4px" }}>
                      Skills {item.skill_match_score.toFixed(0)}% · Text{" "}
                      {item.text_similarity_score.toFixed(0)}%
                    </div>
                  </td>
                  <td style={{ minWidth: "180px" }}>
                    <SkillBadgeList
                      skills={item.matched_skills}
                      variant="matched"
                      emptyLabel="None matched"
                    />
                  </td>
                  <td style={{ minWidth: "180px" }}>
                    <SkillBadgeList
                      skills={item.missing_skills}
                      variant="missing"
                      emptyLabel="No missing skills"
                    />
                  </td>
                  <td style={{ minWidth: "210px", maxWidth: "280px" }}>
                    <span className="table-secondary-text">{item.explanation}</span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onInspectCandidate(item.resume_id)}
                    >
                      <Eye size={14} />
                      View
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
