'use client'

import { useCallback, useEffect, useRef, type RefObject } from 'react'

export const HIGHLIGHT_NAME = 'sat-user-highlight'

type HighlightRegistry = { set(name: string, h: unknown): void; delete(name: string): void }

function registry(): HighlightRegistry | null {
  if (typeof CSS === 'undefined' || typeof Highlight === 'undefined') return null
  return (CSS as unknown as { highlights?: HighlightRegistry }).highlights ?? null
}

/**
 * Exam-style highlighter. While `active`, selecting text inside the container marks it yellow and clicking
 * a mark removes it. It uses the CSS Custom Highlight API, so the rendered math is never edited.
 */
export function useHighlighter(active: boolean, container: RefObject<HTMLElement | null>) {
  const ranges = useRef<Range[]>([])

  const paint = useCallback(() => {
    const reg = registry()
    if (!reg) return
    if (ranges.current.length === 0) reg.delete(HIGHLIGHT_NAME)
    else reg.set(HIGHLIGHT_NAME, new Highlight(...ranges.current))
  }, [])

  const clear = useCallback(() => {
    ranges.current = []
    paint()
  }, [paint])

  useEffect(() => {
    const el = container.current
    if (!active || !el) return
    const onUp = () => {
      const selection = window.getSelection()
      if (!selection || selection.rangeCount === 0) return
      const range = selection.getRangeAt(0)
      if (!el.contains(range.commonAncestorContainer)) return
      if (range.collapsed) {
        const before = ranges.current.length
        ranges.current = ranges.current.filter(
          r => !r.isPointInRange(range.startContainer, range.startOffset)
        )
        if (ranges.current.length !== before) paint()
        return
      }
      ranges.current.push(range.cloneRange())
      selection.removeAllRanges()
      paint()
    }
    el.addEventListener('mouseup', onUp)
    return () => el.removeEventListener('mouseup', onUp)
  }, [active, container, paint])

  useEffect(
    () => () => {
      ranges.current = []
      registry()?.delete(HIGHLIGHT_NAME)
    },
    []
  )

  return { clear, supported: registry() !== null }
}
