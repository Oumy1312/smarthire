import { api, apiForm, ApiError } from "./api"

export const CONSENT_LABEL =
  "J'accepte l'analyse automatisée de ce CV. Le résultat est une aide, pas une décision de recrutement."

export type ApplyResult = {
  id: number
  job_title: string
  company_name: string
  created_at: string
  transmitted: boolean
  message: string
}

export type CheckResult = {
  id: number
  job_id: number
  job_title: string
  company_name: string
  verdict: string
  undetected_skills: string[]
  recommendations: string[]
  created_at: string
  transmitted: boolean
  message: string
}

export type History = {
  role: "candidat" | "entreprise"
  applications: {
    id: number
    job_id: number
    job_title: string
    company_name: string
    created_at: string
    transmitted: boolean
    interview_granted: boolean
    questions: QuestionRow[]
  }[]
  checks: CheckResult[]
  jobs: { id: number; title: string; status: string; applications_count: number }[]
}

export type MatchRow = {
  label: string
  kind: string
  bucket: string
  status: string
  status_label: string
  points: number
  excerpt: string
}

export type QuestionRow = { id: number; text: string; basis: string }

export type CompanyList = {
  warning: string
  weights: Record<string, number>
  threshold: number
  embedder: string
  applications: {
    id: number
    rank: number
    candidate_name: string
    candidate_email: string
    score: number
    verdict: string
    interview_granted: boolean
    created_at: string
  }[]
}

export type ApplicationSheet = {
  warning: string
  weights: Record<string, number>
  threshold: number
  embedder: string
  application: {
    id: number
    candidate_name: string
    candidate_email: string
    score: number
    verdict: string
    created_at: string
    subscores: Record<string, number | null>
    effective_weights: Record<string, number>
    matches: MatchRow[]
    criteria: MatchRow[]
    questions: QuestionRow[]
    recommendations: string[]
    interview_granted: boolean
  }
}

export const WEIGHT_LABELS: Record<string, string> = {
  technical: "Compétences techniques",
  experience: "Expérience",
  education: "Formation et certifications",
  soft: "Compétences transversales",
  semantic: "Similarité CV / offre",
}

function withCv(file: File): FormData {
  const form = new FormData()
  form.append("consent", "true")
  form.append("cv", file)
  return form
}

export function applyToJob(token: string, jobId: number, file: File) {
  return apiForm<ApplyResult>(`/jobs/${jobId}/applications`, withCv(file), token)
}

export function checkJob(token: string, jobId: number, file: File) {
  return apiForm<CheckResult>(`/jobs/${jobId}/check`, withCv(file), token)
}

export function loadHistory(token: string) {
  return api<History>("/me/history", { token })
}

export function withdrawApplication(token: string, applicationId: number) {
  return api<void>(`/applications/${applicationId}`, { method: "DELETE", token })
}

export function deleteAccount(token: string) {
  return api<void>("/me", { method: "DELETE", token })
}

export function listApplications(token: string, jobId: number) {
  return api<CompanyList>(`/jobs/${jobId}/applications`, { token })
}

export function loadApplication(token: string, applicationId: number) {
  return api<ApplicationSheet>(`/applications/${applicationId}`, { token })
}

export function grantInterview(token: string, applicationId: number) {
  return api<{ interview_granted: boolean; message: string }>(`/applications/${applicationId}/interview`, {
    method: "POST",
    token,
  })
}

export function saveQuestion(token: string, applicationId: number, questionId: number, text: string) {
  return api<QuestionRow>(`/applications/${applicationId}/questions/${questionId}`, {
    method: "PUT",
    token,
    body: { text },
  })
}

export async function downloadRanking(token: string, jobId: number) {
  let response: Response
  try {
    response = await fetch(`/api/jobs/${jobId}/ranking.pdf`, { headers: { Authorization: `Bearer ${token}` } })
  } catch {
    throw new ApiError(0, "Le serveur est injoignable. Démarrez le backend puis réessayez.")
  }
  if (!response.ok) throw new ApiError(response.status, "L'export n'a pas pu être préparé.")
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = "classement.pdf"
  link.click()
  URL.revokeObjectURL(url)
}

export function scorePercent(score: number) {
  return `${(score * 100).toFixed(1)} / 100`
}
