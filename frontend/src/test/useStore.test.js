import { describe, it, expect, beforeEach } from 'vitest'
import { useStore } from './useStore'

describe('useStore', () => {
  beforeEach(() => {
    // إعادة تعيين الحالة قبل كل اختبار
    useStore.getState().reset()
  })

  it('initializes with default values', () => {
    const state = useStore.getState()
    expect(state.prompt).toBe('')
    expect(state.isGenerating).toBe(false)
    expect(state.progress).toBe(0)
  })

  it('startJob sets isGenerating to true', () => {
    useStore.getState().startJob('job-123')
    const state = useStore.getState()
    expect(state.isGenerating).toBe(true)
    expect(state.jobId).toBe('job-123')
    expect(state.progress).toBe(0)
  })

  it('jobDone sets progress to 100 and videoReady to true', () => {
    useStore.getState().startJob('job-123')
    useStore.getState().jobDone()
    const state = useStore.getState()
    expect(state.isGenerating).toBe(false)
    expect(state.progress).toBe(100)
    expect(state.videoReady).toBe(true)
  })

  it('jobError clears generating state and sets errorMsg', () => {
    useStore.getState().startJob('job-123')
    useStore.getState().jobError('Something failed')
    const state = useStore.getState()
    expect(state.isGenerating).toBe(false)
    expect(state.errorMsg).toBe('Something failed')
  })

  it('updateProgress updates pct and message', () => {
    useStore.getState().updateProgress(42, 'Almost there')
    const state = useStore.getState()
    expect(state.progress).toBe(42)
    expect(state.statusMsg).toBe('Almost there')
  })
})
