import { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Loader2,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { uploadResumes } from "../api/resumesApi.js";

const ALLOWED_EXTENSIONS = [".pdf", ".docx"];
const MAX_SIZE_MB = 10;

function isSupportedFile(file) {
  const lower = file.name.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(kb / 1024).toFixed(2)} MB`;
}

export default function ResumeUpload({ onUploadSuccess }) {
  const fileInputRef = useRef(null);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [errorMessage, setErrorMessage] = useState("");
  const [uploadResult, setUploadResult] = useState(null);

  const addFiles = (incomingList) => {
    const incoming = Array.from(incomingList || []);
    if (incoming.length === 0) return;

    setErrorMessage("");
    setUploadResult(null);

    const rejected = [];
    const valid = [];

    for (const file of incoming) {
      if (!isSupportedFile(file)) {
        rejected.push(`${file.name} (unsupported format — only PDF/DOCX allowed)`);
        continue;
      }
      if (file.size > MAX_SIZE_MB * 1024 * 1024) {
        rejected.push(`${file.name} (exceeds ${MAX_SIZE_MB} MB limit)`);
        continue;
      }
      if (file.size === 0) {
        rejected.push(`${file.name} (file is empty)`);
        continue;
      }
      valid.push(file);
    }

    if (rejected.length > 0) {
      setErrorMessage(`Skipped invalid file(s): ${rejected.join("; ")}`);
    }

    if (valid.length > 0) {
      setSelectedFiles((prev) => {
        const existingKeys = new Set(prev.map((f) => `${f.name}:${f.size}`));
        const additions = valid.filter((f) => !existingKeys.has(`${f.name}:${f.size}`));
        return [...prev, ...additions];
      });
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragging(false);
    addFiles(event.dataTransfer.files);
  };

  const removeFile = (indexToRemove) => {
    setSelectedFiles((prev) => prev.filter((_, idx) => idx !== indexToRemove));
  };

  const handleUpload = async () => {
    if (selectedFiles.length === 0 || uploading) return;
    setUploading(true);
    setProgress(0);
    setErrorMessage("");
    setUploadResult(null);

    try {
      const response = await uploadResumes(selectedFiles, (pct) => setProgress(pct));
      setUploadResult(response);
      setSelectedFiles([]);
      if (fileInputRef.current) fileInputRef.current.value = "";
      if (typeof onUploadSuccess === "function") {
        await onUploadSuccess(response);
      }
    } catch (err) {
      setErrorMessage(err.message || "Failed to upload resumes.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <section className="card">
      <div
        className={`dropzone ${isDragging ? "dragging" : ""}`}
        onClick={() => fileInputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            fileInputRef.current?.click();
          }
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          multiple
          hidden
          onChange={(e) => addFiles(e.target.files)}
        />
        <div className="dropzone-icon">
          <UploadCloud size={26} />
        </div>
        <h2 className="dropzone-title">Drag and drop resumes here, or click to browse</h2>
        <p className="dropzone-subtitle">
          Supports multiple PDF and DOCX files · Max {MAX_SIZE_MB} MB per file
        </p>
      </div>

      {selectedFiles.length > 0 && (
        <div className="file-queue">
          <div className="section-header" style={{ marginBottom: "4px" }}>
            <span style={{ fontWeight: 600, fontSize: "0.9rem" }}>
              Ready to upload ({selectedFiles.length} file{selectedFiles.length > 1 ? "s" : ""})
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setSelectedFiles([])}
              disabled={uploading}
            >
              Clear All
            </button>
          </div>

          {selectedFiles.map((file, idx) => (
            <div key={`${file.name}-${idx}`} className="file-queue-item">
              <div className="file-queue-info">
                <FileText size={16} color="#4f46e5" />
                <span className="file-queue-name">{file.name}</span>
                <span className="file-queue-size">{formatBytes(file.size)}</span>
              </div>
              <button
                type="button"
                className="btn btn-danger-ghost btn-sm"
                onClick={() => removeFile(idx)}
                disabled={uploading}
                aria-label={`Remove ${file.name}`}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}

          <div style={{ marginTop: "8px", display: "flex", gap: "10px", alignItems: "center" }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleUpload}
              disabled={uploading}
            >
              {uploading ? (
                <>
                  <Loader2 size={16} className="spin" />
                  Uploading & Parsing ({progress}%)
                </>
              ) : (
                <>
                  <UploadCloud size={16} />
                  Upload & Analyze Resumes
                </>
              )}
            </button>
          </div>

          {uploading && (
            <div className="progress-track" aria-label="Upload progress">
              <div className="progress-fill" style={{ width: `${progress}%` }} />
            </div>
          )}
        </div>
      )}

      {errorMessage && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "1px" }} />
          <span>{errorMessage}</span>
        </div>
      )}

      {uploadResult && (
        <div className="alert alert-success" role="status">
          <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: "1px" }} />
          <div>
            <strong>{uploadResult.message}</strong>
            <div style={{ marginTop: "4px", fontSize: "0.84rem" }}>
              Extracted profiles & skills for {uploadResult.uploaded_count} resume(s).
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
