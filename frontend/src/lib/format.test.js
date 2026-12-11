import { describe, expect, it } from 'vitest'
import { statusColor } from './format'

describe('statusColor', () => {
  it('maps known states', () => {
    expect(statusColor('normal')).toBe('#22C55E')
    expect(statusColor('critical')).toBe('#EF4444')
    expect(statusColor('unknown')).toBe('#8A97B5')
  })
})
