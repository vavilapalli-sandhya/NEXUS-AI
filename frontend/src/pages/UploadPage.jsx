import { useState } from "react";
import CandidateCard from "../components/CandidateCard.jsx";
import ResumeUpload from "../components/ResumeUpload.jsx";

export default function UploadPage({
  resumes,
  onUploadComplete,
  onInspectResume,
  onDeleteResume,
  deletingId,
}) {
  const [recentIds, setRecentIds] = useState([]);

  const handleSuccess = async (uploadResponse) => {
    const ids = (uploadResponse?.resumes || []).map((item) => item.id);
    setRecentIds(ids);
    if (typeof onUploadComplete === "function") {
      await onUploadComplete();
    }
  };

  const recentResumes =
    recentIds.length > 0
      ? resumes.filter((item) => recentIds.includes(item.id))
      : resumes.slice(0, 3);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
      <ResumeUpload onUploadSuccess={handleSuccess} />

      <section>
        <div className="section-header">
          <h2 className="section-title">
            {recentIds.length > 0
              ? `Just Uploaded & Parsed (${recentResumes.length})`
              : `Recently Uploaded Resumes (${recentResumes.length})`}
          </h2>
        </div>

        {recentResumes.length === 0 ? (
          <div className="card empty-state">
            Uploaded resumes and their extracted candidate information will appear here.
          </div>
        ) : (
          <div className="cards-grid">
            {recentResumes.map((resume) => (
              <CandidateCard
                key={resume.id}
                resume={resume}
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
