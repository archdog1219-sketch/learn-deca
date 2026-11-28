'use client'

import React from 'react'
import RichMarkdownRenderer from '@/components/common/RichMarkdownRenderer'

const PROTECTED: RegExp[] = [
  /```[\s\S]*?```/g,
  /`[^`\n]+`/g,
  /\$\$[\s\S]*?\$\$/g,
  /\\\[[\s\S]*?\\\]/g,
  /\\\([\s\S]*?\\\)/g,
  // pandoc rule: opener has a non-space after it; closer has a non-space before it and no digit after it
  /(?<![\\$])\$(?=[^\s$])(?:[^$\\\n]|\\.)+?(?<=[^\s\\])\$(?!\d)/g,
]
const RAW_MATH = [/[\w)]\^[\w(]/, /sqrt\(/, /[\w)]\*[\w(]/]

/** True when text still contains un-typeset math such as `x^2` or `a*b` outside code and $...$. */
export function hasRawMath(text: string): boolean {
  let rest = text
  for (const pattern of PROTECTED) rest = rest.replace(pattern, ' ')
  return RAW_MATH.some(pattern => pattern.test(rest))
}

export function SatMath({ text, className }: { text: string; className?: string }) {
  if (hasRawMath(text)) {
    return (
      <div className={className}>
        <span
          data-testid="sat-format-issue"
          className="inline-block rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-1 text-xs text-amber-700 dark:text-amber-300"
        >
          Formatting issue: this expression could not be typeset.
        </span>
        <details className="mt-1 text-xs text-[var(--muted-foreground,#6b7280)]">
          <summary>Show raw text</summary>
          <pre className="whitespace-pre-wrap">{text}</pre>
        </details>
      </div>
    )
  }
  return <RichMarkdownRenderer content={text} className={className} variant="compact" enableMath />
}
