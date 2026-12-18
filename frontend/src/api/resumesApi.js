import { apiRequest, uploadWithProgress } from "./client.js";

export function checkHealth() {
  return apiRequest("/health");
}

export function getDashboardStats() {
  return apiRequest("/dashboard/stats");
}

export function listResumes() {
  return apiRequest("/resumes");
}

export function getResumeDetail(resumeId) {
  return apiRequest(`/resumes/${resumeId}`);
}

export function uploadResumes(files, onProgress) {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  return uploadWithProgress("/resumes/upload", formData, onProgress);
}

export function reparseResume(resumeId) {
  return apiRequest(`/resumes/${resumeId}/reparse`, { method: "POST" });
}

export function deleteResume(resumeId) {
  return apiRequest(`/resumes/${resumeId}`, { method: "DELETE" });
}
