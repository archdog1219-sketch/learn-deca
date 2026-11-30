import { apiFetch, apiUrl } from '@/lib/api'
import type {
  AnswerResult,
  BankImportJob,
  BankQuestion,
  Explanation,
  CaseReview,
  CaseStudy,
  MasteryView,
  MockExam,
  MockHistoryRow,
  MockResult,
  PracticeTrack,
  QuizResult,
  QuizStart,
  MistakeSummary,
  PublicQuestion,
  Routing,
  HelperPreset,
  SatProfile,
  SkillRow,
  UsageTotals,
} from './types'

export class SatApiError extends Error {
  constructor(
    readonly code: string,
    readonly hint: string,
    readonly status: number
  ) {
    super(hint || code)
    this.name = 'SatApiError'
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(apiUrl(`/api/sat${path}`), init)
  if (!response.ok) {
    let code = 'http_error'
    let hint = `${response.status} ${response.statusText}`.trim()
    try {
      const body = await response.json()
      const detail = body?.detail
      if (detail && typeof detail === 'object') {
        code = String(detail.code ?? code)
        hint = String(detail.hint ?? hint)
      } else if (typeof detail === 'string') {
        hint = detail
      }
    } catch {
      /* body was not JSON; the status line is all we have */
    }
    throw new SatApiError(code, hint, response.status)
  }
  return (await response.json()) as T
}

const send = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const bankImageUrl = (questionId: string, kind: 'question' | 'rationale') =>
  `/api/sat/bank/image/${encodeURIComponent(questionId)}/${kind}`

export const bankPartUrl = (questionId: string, part: 'stem' | 'A' | 'B' | 'C' | 'D') =>
  `/api/sat/bank/image/${encodeURIComponent(questionId)}/question/${part}`

export const satApi = {
  profile: () => call<SatProfile>('/profile'),
  updateProfile: (body: {
    onboarded?: boolean
    auth_mode?: string
    tutor_style?: string
    cluster?: string
  }) =>
    call<SatProfile>('/profile', send('POST', body)),
  areas: () => call<{ areas: { id: string; name: string; domain: string; questions: number; renamable: boolean }[] }>('/areas'),
  nameArea: (id: string, name: string) => call<{ ok: boolean }>(`/areas/${encodeURIComponent(id)}/name`, send('POST', { name })),
  startBankImport: (file: File, confirmedOpus: boolean) => {
    const form = new FormData()
    form.append('file', file)
    return call<{ job_id: string }>(`/bank/import/start?confirmed_opus=${confirmedOpus}`, {
      method: 'POST',
      body: form,
    })
  },
  bankImportJob: (id: string) => call<BankImportJob>(`/bank/import/jobs/${id}`),
  cancelBankImport: (id: string) =>
    call<BankImportJob>(`/bank/import/jobs/${id}/cancel`, { method: 'POST' }),
  commitBank: (questions: BankQuestion[]) =>
    call<{ inserted: number }>('/bank/import/commit', send('POST', { questions })),
  browseBank: (p: { skill_id?: string; source?: string; q?: string; offset?: number; limit?: number }) => {
    const qs = new URLSearchParams()
    Object.entries(p).forEach(([k, v]) => v !== undefined && v !== '' && qs.set(k, String(v)))
    return call<{ total: number; items: PublicQuestion[] }>(`/bank/browse?${qs.toString()}`)
  },
  generateQuestions: (skill_id: string, n: number) =>
    call<{ added: number; ids: string[]; problems: string[] }>('/bank/generate', send('POST', { skill_id, n })),
  removeQuestion: (id: string) => call<{ removed: boolean }>(`/bank/question/${encodeURIComponent(id)}/remove`, send('POST', {})),
  planStatus: () => call<{ limit_active: boolean; seconds_left: number; helper_set: boolean }>('/plan-status'),
  bankCounts: () => call<Record<string, number>>('/bank/counts'),
  skillMap: () => call<{ skills: SkillRow[] }>('/skillmap'),
  diagnostic: () =>
    call<{ questions: PublicQuestion[]; missing_skills: string[] }>('/diagnostic', {
      method: 'POST',
    }),
  next: (body: { skill_ids?: string[]; exclude?: string[]; domain_id?: string; track?: PracticeTrack }) =>
    call<PublicQuestion>('/practice/next', send('POST', { skill_ids: [], exclude: [], ...body })),
  answer: (body: { question_id: string; answer: string; time_seconds?: number }) =>
    call<AnswerResult>('/practice/answer', send('POST', body)),
  reviewSummary: () => call<{ open: number }>('/review/summary'),
  reviewNext: (exclude: string[]) => call<PublicQuestion>('/review/next', send('POST', { exclude })),
  explain: (body: { question_id: string; answer: string; deep?: boolean; confirmed?: boolean }) =>
    call<Explanation>('/practice/explain', send('POST', body)),
  chat: (body: {
    question_id: string
    answer: string
    explanation: string
    history: { role: 'user' | 'assistant'; content: string }[]
    message: string
  }) => call<{ text: string; model: string }>('/practice/chat', send('POST', body)),
  tagMistake: (attemptId: string, reason: string) =>
    call<{ ok: boolean }>('/practice/mistake', send('POST', { attempt_id: attemptId, reason })),
  mistakes: () => call<MistakeSummary>('/mistakes'),
  mastery: (track: PracticeTrack = 'mixed') => call<MasteryView>(`/mastery?track=${track}`),
  quizStart: (quizId: string) => call<QuizStart>('/quiz/start', send('POST', { quiz_id: quizId })),
  quizSubmit: (quizId: string, answers: { question_id: string; answer: string; time_seconds?: number }[]) =>
    call<QuizResult>('/quiz/submit', send('POST', { quiz_id: quizId, answers })),
  skipDomain: (domainId: string) =>
    call<{ ok: boolean }>('/mastery/skip', send('POST', { domain_id: domainId })),
  unskipDomain: (domainId: string) =>
    call<{ ok: boolean }>('/mastery/unskip', send('POST', { domain_id: domainId })),
  routing: () => call<Routing>('/settings/routing'),
  helperPresets: () => call<{ presets: HelperPreset[] }>('/settings/helper/presets'),
  helperTest: (body: { base_url: string; model: string; api_key?: string }) => call<{ ok: boolean; model: string }>('/settings/helper/test', send('POST', body)),
  saveRouting: (routing: Routing) => call<Routing>('/settings/routing', send('PUT', routing)),
  usage: () => call<UsageTotals>('/usage'),
  mockStart: (body: { n?: number; minutes?: number } = {}) =>
    call<MockExam>('/exam/mock/start', send('POST', body)),
  mockSubmit: (
    answers: { question_id: string; answer: string | null; time_seconds?: number }[],
    secondsUsed: number
  ) => call<MockResult>('/exam/mock/submit', send('POST', { answers, seconds_used: secondsUsed })),
  caseNew: (focus?: string) => call<CaseStudy>('/case/new', send('POST', focus ? { focus } : {})),
  caseReview: (study: CaseStudy, response: string) =>
    call<CaseReview>('/case/review', send('POST', { case: study, response })),
  mockHistory: () => call<{ exams: MockHistoryRow[] }>('/exam/mock/history'),
}
