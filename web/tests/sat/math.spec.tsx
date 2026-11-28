import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { SatMath } from '@/features/sat/SatMath'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))
initI18n('en')

it('shows dollar amounts and formulas exactly as the exam prints them, never as typeset math', async () => {
  const text = 'Current assets are $90,000 and inventory is $30,000, so Quick ratio = ($90,000 − $30,000) ÷ $40,000 = 1.5'
  const { container } = render(<SatMath text={text} />)
  await waitFor(() => expect(container.textContent).toContain('Quick ratio = ($90,000'))
  expect(container.textContent).toContain('$90,000 and inventory is $30,000')
  expect(container.querySelector('.katex')).toBeNull()
  expect(screen.queryByTestId('sat-format-issue')).toBeNull()
})

it('never shows a formatting warning for ordinary exam text', () => {
  render(<SatMath text="Break-even units = Fixed costs ÷ (Price − Variable cost) and x^2 appears in no DECA answer" />)
  expect(screen.queryByTestId('sat-format-issue')).toBeNull()
})
