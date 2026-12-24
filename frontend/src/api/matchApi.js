
import { apiRequest } from "./client.js";

export function matchCandidates(payload) {
  return apiRequest("/match", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listJobs() {
  return apiRequest("/jobs");
}

export function getJobRankings(jobId) {
  return apiRequest(`/match/job/${jobId}`);
}

export function deleteJob(jobId) {
  return apiRequest(`/jobs/${jobId}`, {
    method: "DELETE",
  });
}
