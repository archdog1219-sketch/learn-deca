import React from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import SimpleMarkdownRenderer from '@/components/common/SimpleMarkdownRenderer'
import type { MarkdownRendererProps } from '@/components/common/markdown-renderer-types'
import { SatMath, hasRawMath } from '@/features/sat/SatMath'
import { initI18n } from '@/i18n/init'

vi.mock('next/dynamic', () => ({
  default: () => (props: MarkdownRendererProps) => <SimpleMarkdownRenderer {...props} />,
}))
initI18n('en')

it('typesets delimited math with KaTeX', async () => {
  const { container } = render(<SatMath text="Solve $x^2=4$." />)
  await waitFor(() => expect(container.querySelector('.katex')).not.toBeNull())
  expect(screen.queryByTestId('sat-format-issue')).toBeNull()
})

it('flags plain-text math instead of showing it raw', () => {
  render(<SatMath text="(x*2x)^2 = y" />)
  expect(screen.getByTestId('sat-format-issue')).toBeInTheDocument()
})

it.each([
  ['x^2 = 4', true],
  ['(x*2x)^2', true],
  ['sqrt(16)', true],
  ['$x^2 = 4$', false],
  ['It costs $5 and $10.', false],
  ['use `a*b^2` here', false],
  ['**bold** and * bullet', false],
  ['plain words only', false],
])('hasRawMath(%j) is %s', (text, expected) => {
  expect(hasRawMath(text)).toBe(expected)
})
