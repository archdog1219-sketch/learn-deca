'use client'

import React from 'react'
import RichMarkdownRenderer from '@/components/common/RichMarkdownRenderer'

/** Exam text is plain: dollar amounts, percentages and formulas written out. It is shown as typed, with Markdown styling only. */
export function SatMath({ text, className }: { text: string; className?: string }) {
  return <RichMarkdownRenderer content={text} className={className} variant="compact" />
}
