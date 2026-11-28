'use client'

import React from 'react'
import type { MasteryView, RoadmapArea, RoadmapItem } from '../types'

interface Props {
  mastery: MasteryView
  /** An area picked by hand on the roadmap; null follows the current one. */
  selected: string | null
  onSelect: (domainId: string | null) => void
  onStartQuiz: (quizId: string) => void
  onSkip: (domainId: string) => void
  onUnskip: (domainId: string) => void
  onChangeTrack: () => void
}

const TRACK_LABEL = { finance: 'Finance', core: 'Business foundations', mixed: 'Whole exam' }
const AREA_ICON = { new: '', learning: '', quiz_ready: '★', mastered: '✓', skipped: '↷' }
const PURPLE = '#7c6fd6'

function Bar({ label, percent }: { label: string; percent: number }) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      className="h-2.5 w-full overflow-hidden rounded-full bg-[var(--muted,#e5e7eb)]"
    >
      <div className="h-full rounded-full transition-all" style={{ width: `${percent}%`, background: PURPLE }} />
    </div>
  )
}

function SkillBox({ item, current, needed }: { item: RoadmapItem; current: boolean; needed: number }) {
  const fill = item.status === 'done' ? 100 : Math.min(100, Math.round((item.recent_correct / needed) * 100))
  return (
    <div
      data-testid={`box-${item.id}`}
      data-status={item.status}
      title={`${item.name}${item.status === 'done' ? ' — done' : ''}`}
      className={`flex h-7 w-7 items-center justify-center rounded border-2 text-xs font-bold text-white ${
        item.status === 'new' ? 'border-neutral-300 dark:border-neutral-600' : ''
      } ${
        current ? 'ring-2 ring-offset-2 ring-[var(--primary,#2563eb)]' : ''
      }`}
      style={{
        borderColor: item.status === 'new' ? undefined : PURPLE,
        background:
          item.status === 'done'
            ? PURPLE
            : item.status === 'learning'
              ? `linear-gradient(to top, ${PURPLE}66 ${fill}%, transparent ${fill}%)`
              : undefined,
      }}
    >
      {item.status === 'done' ? '✓' : ''}
    </div>
  )
}

function QuizBox({ item, onStart }: { item: RoadmapItem; onStart: (id: string) => void }) {
  const isTest = item.kind === 'test'
  const number = item.id.split(':cp')[1]
  const label = isTest ? 'Area test' : `Checkpoint ${number}`
  return (
    <div data-testid={`box-${item.id}`} data-status={item.status} className="flex items-center">
      <button
        type="button"
        aria-label={`${label} quiz`}
        title={`${label}${item.status === 'passed' ? ' — passed' : item.status === 'ready' ? ' — ready' : ' — you can take it any time'}`}
        onClick={() => item.quiz_id && onStart(item.quiz_id)}
        className={`flex h-8 w-8 items-center justify-center rounded border text-sm ${
          item.status === 'passed'
            ? 'border-transparent text-white'
            : item.status === 'ready'
              ? 'border-2 font-bold'
              : 'opacity-50'
        }`}
        style={{
          background: item.status === 'passed' ? PURPLE : undefined,
          borderColor: item.status === 'ready' ? PURPLE : undefined,
        }}
      >
        {isTest ? '★' : '⚡'}
      </button>
    </div>
  )
}

function Strip({ area, needed, onStartQuiz }: { area: RoadmapArea; needed: number; onStartQuiz: (id: string) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2" role="list" aria-label={`${area.name} roadmap`}>
      {area.items.map(item => (
        <div role="listitem" key={item.id}>
          {item.kind === 'skill' ? (
            <SkillBox item={item} current={item.id === area.current_skill} needed={needed} />
          ) : (
            <QuizBox item={item} onStart={onStartQuiz} />
          )}
        </div>
      ))}
    </div>
  )
}

export function Roadmap({ mastery, selected, onSelect, onStartQuiz, onSkip, onUnskip, onChangeTrack }: Props) {
  const shown = selected ?? mastery.current
  const area = mastery.domains.find(d => d.id === shown)
  const skills = area?.items.filter(i => i.kind === 'skill') ?? []
  const doneSkills = skills.filter(i => i.status === 'done').length
  const areaPercent = !area ? 0 : area.status === 'mastered' ? 100 : skills.length ? Math.round((doneSkills / skills.length) * 100) : 0
  const skill = skills.find(i => i.id === area?.current_skill)
  const test = area?.items.find(i => i.kind === 'test')
  const nextCheckpoint = area?.items.find(i => i.kind === 'checkpoint' && i.status === 'ready')
  const skillPercent = skill ? Math.min(100, Math.round((skill.recent_correct / mastery.skill_needed) * 100)) : 0

  return (
    <section aria-label="Mastery roadmap" className="space-y-4 rounded-xl border bg-[var(--card,transparent)] p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-[14rem] flex-1 space-y-1.5">
          <div className="flex items-baseline justify-between gap-3">
            <p className="text-sm font-semibold">{`Course mastery: ${mastery.course_percent}%`}</p>
            <p className="text-xs text-[var(--muted-foreground,#6b7280)]">{TRACK_LABEL[mastery.track]}</p>
          </div>
          <Bar label="Course progress" percent={mastery.course_percent} />
        </div>
        <button type="button" onClick={onChangeTrack} className="rounded-md border px-3 py-1.5 text-xs">
          Change what I&apos;m practicing
        </button>
      </div>

      <div className="flex flex-wrap gap-2" role="group" aria-label="Areas">
        {mastery.domains.map(d => (
          <button
            key={d.id}
            type="button"
            aria-current={d.id === shown ? 'step' : undefined}
            onClick={() => onSelect(d.id === mastery.current ? null : d.id)}
            className={`rounded-full border px-3 py-1 text-sm ${
              d.id === shown ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)]/10 font-semibold' : ''
            } ${d.status === 'mastered' || d.status === 'skipped' ? 'opacity-70' : ''}`}
          >
            {AREA_ICON[d.status] && <span aria-hidden="true">{AREA_ICON[d.status]} </span>}
            {d.name}
          </button>
        ))}
      </div>

      {area ? (
        <div className="space-y-3 border-t pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-base font-semibold">
              {area.status === 'mastered'
                ? `${area.name} is mastered ✓`
                : area.status === 'skipped'
                  ? `${area.name} is skipped`
                  : `Now: ${area.name} › ${skill ? skill.name : 'Area test'}`}
            </p>
            <div className="flex gap-2">
              {area.status === 'skipped' ? (
                <button type="button" onClick={() => onUnskip(area.id)} className="rounded-md border px-3 py-1 text-sm">
                  Resume this area
                </button>
              ) : (
                area.status !== 'mastered' && (
                  <button type="button" onClick={() => onSkip(area.id)} className="rounded-md border px-3 py-1 text-sm">
                    Skip this area
                  </button>
                )
              )}
            </div>
          </div>

          <Strip area={area} needed={mastery.skill_needed} onStartQuiz={onStartQuiz} />
          <Bar label={`${area.name} progress`} percent={areaPercent} />
          <p className="text-xs text-[var(--muted-foreground,#6b7280)]">{`${doneSkills} of ${skills.length} skills done in ${area.name}`}</p>

          {skill && (
            <div className="space-y-1.5">
              <p className="text-sm">
                {skill.recent_n === 0
                  ? `Not started — get ${mastery.skill_needed} of ${mastery.skill_window} right to finish this skill`
                  : `${skill.recent_correct} of your last ${skill.recent_n} right — need ${mastery.skill_needed}`}
              </p>
              <Bar label={`${skill.name} progress`} percent={skillPercent} />
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            {nextCheckpoint?.quiz_id && (
              <button
                type="button"
                onClick={() => onStartQuiz(nextCheckpoint.quiz_id!)}
                className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white"
              >
                Take the checkpoint<span aria-hidden="true"> ⚡</span>
              </button>
            )}
            {test?.quiz_id && area.status !== 'mastered' && (
              <button
                type="button"
                onClick={() => onStartQuiz(test.quiz_id!)}
                className={
                  test.status === 'ready'
                    ? 'rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white'
                    : 'rounded-md border px-3 py-1.5 text-sm'
                }
              >
                {test.status === 'ready' ? (
                  <>
                    {`Take the ${area.name} area test`}
                    <span aria-hidden="true"> ★</span>
                  </>
                ) : (
                  'Take the area test anyway'
                )}
              </button>
            )}
          </div>
        </div>
      ) : (
        <p className="border-t pt-3 text-sm">
          Every area is mastered or skipped. Practice is drawing from your weakest skills.
        </p>
      )}
    </section>
  )
}
