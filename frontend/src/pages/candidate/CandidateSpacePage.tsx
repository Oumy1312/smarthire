import { useEffect, useState } from "react"
import { Navigate } from "react-router-dom"
import { DeleteAccount } from "../../components/account/DeleteAccount"
import { CvPanel } from "../../components/candidate/CvPanel"
import { loadHistory, withdrawApplication, type History } from "../../lib/analysis"
import { useAuth } from "../../lib/auth"
import { EXPERIENCE_LABELS, listOpenJobs, tokenOrThrow, type Job } from "../../lib/jobs"
import { usePageTitle } from "../../lib/usePageTitle"

/** Espace du candidat connecté : identité du compte, puis offres ouvertes, sans score. */
export function CandidateSpacePage() {
  usePageTitle("Espace candidat")
  const { user, ready } = useAuth()
  const [jobs, setJobs] = useState<Job[]>([])
  const [history, setHistory] = useState<History | null>(null)
  const [panel, setPanel] = useState<{ id: number; mode: "apply" | "check" } | null>(null)
  const [withdrawing, setWithdrawing] = useState<number | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    if (!user || user.role !== "candidat") return
    let cancelled = false
    const token = tokenOrThrow()
    listOpenJobs(token)
      .then((loaded) => {
        if (!cancelled) setJobs(loaded)
      })
      .catch((caught: unknown) => {
        if (!cancelled) setError(caught instanceof Error ? caught.message : "Impossible de charger les postes.")
      })
    loadHistory(token)
      .then((loaded) => {
        if (!cancelled) setHistory(loaded)
      })
      .catch((caught: unknown) => {
        if (!cancelled) setError(caught instanceof Error ? caught.message : "Impossible de charger l'historique.")
      })
    return () => {
      cancelled = true
    }
  }, [user])

  if (!ready) return <p className="px-6 py-16 text-ink-soft">Chargement…</p>
  if (!user) return <Navigate to="/connexion?next=/candidat" replace />
  if (user.role === "entreprise") return <Navigate to="/entreprise" replace />

  return (
    <section className="mx-auto w-full max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
      <article className="overflow-hidden rounded-xl bg-paper-2 ring-1 ring-line">
        <div className="grid gap-5 p-6 sm:grid-cols-[auto_1fr] sm:items-center sm:p-8">
          <p
            className="grid h-14 w-14 place-items-center rounded-lg bg-pine-dark text-lg font-semibold text-paper"
            aria-hidden
          >
            {initials(user.fullName)}
          </p>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-pine">Espace candidat</p>
            <h1 className="mt-1 font-display text-3xl text-ink">{user.fullName}</h1>
            <p className="mt-2 max-w-xl text-sm text-ink-soft">
              Vos informations de compte. Aucun score n'est affiché ici, et rien n'est transmis à une entreprise tant que vous ne postulez pas.
            </p>
          </div>
        </div>
        <dl className="grid border-t border-line sm:grid-cols-3">
          <Info label="Nom" value={user.fullName} />
          <Info label="E-mail" value={user.email} />
          <Info label="Profil" value={`Candidat · compte ouvert le ${formatDate(user.createdAt)}`} />
        </dl>
      </article>

      <div className="mt-12 flex items-end justify-between gap-4">
        <div>
          <h2 className="font-display text-3xl text-ink">Offres ouvertes</h2>
          <p className="mt-2 max-w-2xl text-ink-soft">
            {jobs.length === 0
              ? "Les postes publiés par les entreprises apparaîtront ici."
              : `${jobs.length} poste${jobs.length > 1 ? "s" : ""} ouvert${jobs.length > 1 ? "s" : ""}.`}
          </p>
        </div>
      </div>

      {error ? <p className="mt-6 rounded-2xl bg-warn-bg px-4 py-3 text-sm text-warn">{error}</p> : null}

      {jobs.length === 0 ? (
        <div className="mt-6 rounded-xl border border-dashed border-line bg-paper-2 px-6 py-12 text-center">
          <h3 className="font-display text-2xl">Aucune offre ouverte</h3>
          <p className="mx-auto mt-3 max-w-md text-sm text-ink-soft">Aucune entreprise n'a publié d'offre ouverte pour le moment.</p>
        </div>
      ) : (
        <ul className="mt-6 space-y-4">
          {jobs.map((job) => (
            <li key={job.id} className="rounded-xl bg-paper-2 p-6 ring-1 ring-line">
              <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-start">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.14em] text-clay">{job.companyName}</p>
                  <h3 className="mt-2 font-display text-2xl text-ink">{job.title}</h3>
                </div>
                <p className="w-fit rounded-md bg-moss px-2.5 py-1 text-xs font-semibold text-pine-dark">
                  {EXPERIENCE_LABELS[job.experienceLevel]}
                </p>
              </div>
              <p className="mt-3 text-sm leading-6 text-ink-soft">{job.description}</p>
              <p className="mt-4 text-sm text-ink">
                <span className="font-semibold">Obligatoires : </span>
                {job.requirements.filter((item) => item.kind === "obligatoire").map((item) => item.label).join(", ")}
              </p>
              <Wished labels={job.requirements.filter((item) => item.kind === "souhaitee").map((item) => item.label)} />
              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setPanel({ id: job.id, mode: "apply" })}
                  className="rounded-full bg-pine-dark px-4 py-2 text-sm font-semibold text-paper"
                >
                  Postuler
                </button>
                <button
                  type="button"
                  onClick={() => setPanel({ id: job.id, mode: "check" })}
                  className="rounded-full px-4 py-2 text-sm font-semibold ring-1 ring-line"
                >
                  Tester ma compatibilité
                </button>
              </div>
              {panel?.id === job.id ? (
                <CvPanel
                  key={`${panel.id}-${panel.mode}`}
                  mode={panel.mode}
                  jobId={job.id}
                  onDone={() => {
                    loadHistory(tokenOrThrow())
                      .then(setHistory)
                      .catch(() => setError("L'historique n'a pas pu être actualisé."))
                  }}
                />
              ) : null}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-12">
        <h2 className="font-display text-3xl">Historique</h2>
        <p className="mt-2 max-w-2xl text-sm text-ink-soft">
          Vos candidatures transmises et vos tests privés. Aucun score n'est affiché.
        </p>
        {history && history.applications.length === 0 && history.checks.length === 0 ? (
          <p className="mt-4 text-sm text-ink-soft">Aucune candidature ni test pour le moment.</p>
        ) : null}
        {history && history.applications.length > 0 ? (
          <ul className="mt-4 space-y-3">
            {history.applications.map((item) => (
              <li key={item.id} className="rounded-xl bg-paper-2 p-5 ring-1 ring-line">
                <p className="text-xs font-semibold uppercase tracking-[0.14em] text-clay">{item.company_name}</p>
                <h3 className="mt-1 font-display text-2xl">{item.job_title}</h3>
                <p className="mt-1 text-sm text-ink-soft">Transmise le {formatDate(item.created_at)}. Aucun score ne vous est communiqué.</p>
                {item.interview_granted ? (
                  <div className="mt-4">
                    <p className="text-sm font-semibold">Préparer l'entretien</p>
                    <p className="mt-1 text-sm text-ink-soft">
                      L'entreprise vous a accordé un entretien. Voici des exemples de questions que vous pouvez préparer. Aucun score n'est affiché.
                    </p>
                    <ul className="mt-3 list-disc space-y-2 pl-5 text-sm">
                      {item.questions.map((question) => (
                        <li key={question.id}>{question.text}</li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-ink-soft">
                    Les exemples de questions d'entretien apparaîtront ici lorsque l'entreprise vous aura accordé un entretien.
                  </p>
                )}
                {withdrawing === item.id ? (
                  <button
                    type="button"
                    onClick={() => {
                      withdrawApplication(tokenOrThrow(), item.id)
                        .then(() => loadHistory(tokenOrThrow()))
                        .then((loaded) => {
                          setHistory(loaded)
                          setWithdrawing(null)
                        })
                        .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : "Retrait impossible."))
                    }}
                    className="mt-3 rounded-full bg-clay px-4 py-2 text-sm font-semibold text-paper"
                  >
                    Confirmer le retrait
                  </button>
                ) : (
                  <button type="button" onClick={() => setWithdrawing(item.id)} className="mt-3 text-sm font-semibold text-pine">
                    Retirer la candidature
                  </button>
                )}
              </li>
            ))}
          </ul>
        ) : null}
        {history && history.checks.length > 0 ? (
          <ul className="mt-4 space-y-3">
            {history.checks.map((item) => (
              <li key={item.id} className="rounded-xl bg-paper-2 p-5 ring-1 ring-line">
                <p className="text-xs font-semibold uppercase tracking-[0.14em] text-pine">Test privé · non transmis</p>
                <h3 className="mt-1 font-display text-2xl">{item.job_title}</h3>
                <p className="mt-1 text-sm">{item.verdict}</p>
                {item.undetected_skills.length > 0 ? (
                  <p className="mt-2 text-sm text-ink-soft">Non détectée : {item.undetected_skills.join(", ")}</p>
                ) : null}
              </li>
            ))}
          </ul>
        ) : null}
      </div>
      <DeleteAccount />
    </section>
  )
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="border-t border-line px-6 py-4 sm:border-t-0 sm:border-l sm:first:border-l-0">
      <dt className="text-xs font-semibold uppercase tracking-wide text-ink-soft">{label}</dt>
      <dd className="mt-1 text-sm text-ink">{value}</dd>
    </div>
  )
}

function Wished({ labels }: { labels: string[] }) {
  if (labels.length === 0) return null
  return (
    <p className="mt-2 text-sm text-ink">
      <span className="font-semibold">Souhaitées : </span>
      {labels.join(", ")}
    </p>
  )
}

function initials(name: string) {
  const letters = name
    .split(" ")
    .filter((part) => part.length > 0)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
  return letters.join("") || "C"
}

function formatDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return "date indisponible"
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "long" }).format(date)
}
