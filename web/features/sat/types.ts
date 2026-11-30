export type AuthMode = 'claude_code' | 'api_key' | 'chatgpt_cli' | 'grok_cli'

export interface ClaudeStatus {
  installed: boolean
  logged_in: boolean
  detail: string
}
export interface SatProfile {
  onboarded: boolean
  source: string | null
  auth_mode: AuthMode
  tutor_style: string
  /** The DECA career cluster being studied, and the choices offered. */
  cluster?: string
  clusters?: string[]
  styles: Record<string, { label: string; blurb: string }>
  claude: ClaudeStatus
  /** Sign-in status of the ChatGPT and Grok command-line apps. */
  subscriptions?: Record<string, { installed: boolean; logged_in: boolean; detail: string }>
}
export interface Choice {
  label: string
  text_latex: string
}
export interface PublicQuestion {
  id: string
  skill_id: string
  kind: 'mcq' | 'grid_in'
  difficulty: 'easy' | 'medium' | 'hard' | null
  stem_latex: string
  passage_latex?: string | null
  section?: 'finance' | 'core'
  /** The question is a picture (equations and figures); see `bankImageUrl`. */
  image?: boolean
  /** The picture can be shown as a stem plus four answer rows (`bankPartUrl`). */
  choice_images?: boolean
  skill_name?: string
  domain_name?: string
  /** Written by the tutor, not taken from an official exam. */
  generated?: boolean
  choices: Choice[] | null
}
export interface BankQuestion extends PublicQuestion {
  key: string
  source: string
}
export interface BankImportPreview {
  questions: BankQuestion[]
  problems: string[]
  pages_via_vision: number
}
export interface BankImportJob {
  state: 'running' | 'done' | 'error' | 'cancelled'
  done: number
  total: number
  filename: string
  found: number
  problems: string[]
  error: string | null
  /** Set for College Board exports, which are added to the bank as they are read. */
  added: number | null
  questions: BankQuestion[] | null
}
export interface SkillRow {
  id: string
  name: string
  domain: string
  accuracy: number
  confidence: number
  n: number
}
export interface AnswerResult {
  /** The skill the exam says this question tests, e.g. "FI:093 Explain the nature of balance sheets". */
  indicator?: string | null
  attempt_id?: string
  correct: boolean
  correct_answer: string
  rationale_text?: string | null
  rationale_image?: boolean
}
export interface Explanation {
  text: string
  model: string
  cached: boolean
}
export interface HelperSettings {
  base_url: string
  model: string
  api_key: string
  api_key_set?: boolean
}
export interface HelperPreset {
  id: string
  label: string
  base_url: string
  model: string
  needs_key: boolean
  help: string
}
export interface Routing {
  helper?: HelperSettings | null
  per_task: Record<string, string>
  pin_all: string | null
  auth_mode: AuthMode
}
export type UsageTotals = Record<string, { calls: number; input: number; output: number }>

export type AreaStatus = 'new' | 'learning' | 'quiz_ready' | 'mastered' | 'skipped'
export type PracticeTrack = 'finance' | 'core' | 'mixed'
export interface RoadmapItem {
  kind: 'skill' | 'checkpoint' | 'test'
  id: string
  name: string
  /** skill: new | learning | done; checkpoint and test: locked | ready | passed */
  status: string
  recent_correct: number
  recent_n: number
  quiz_id: string | null
}
export interface RoadmapArea {
  id: string
  name: string
  section: string
  status: AreaStatus
  current_skill: string | null
  items: RoadmapItem[]
}
export interface MasteryView {
  track: PracticeTrack
  current: string | null
  course_percent: number
  skill_needed: number
  skill_window: number
  domains: RoadmapArea[]
}
export interface QuizStart {
  quiz_id: string
  title: string
  n: number
  pass_needed: number
  questions: PublicQuestion[]
}
export interface QuizResult {
  quiz_id: string
  correct: number
  n: number
  needed: number
  passed: boolean
  results: { question_id: string; correct: boolean; correct_answer: string }[]
}
export interface MistakeSummary {
  by_reason: Record<string, number>
  by_domain: Record<string, Record<string, number>>
  untagged: number
  reasons: Record<string, string>
}

export interface MockExam {
  n: number
  minutes: number
  questions: PublicQuestion[]
}
export interface AreaScore {
  skill_id: string
  name: string
  correct: number
  n: number
}
export interface MockResult {
  correct: number
  n: number
  percent: number
  seconds_used: number
  by_area: AreaScore[]
  misses: { question_id: string; correct_answer: string; student_answer: string | null }[]
}
export interface MockHistoryRow {
  taken_at: number
  correct: number
  n: number
  seconds: number
  percent: number
  by_area: AreaScore[]
}

export interface CaseStudy {
  title: string
  scenario: string
  issues: string[]
  tasks: string[]
  areas: string[]
}
export interface CaseReview {
  scores: { criterion: string; score: number; comment: string }[]
  strengths: string[]
  improvements: string[]
  outline: string
}
