import { describe, expect, it } from 'vitest'
import { ApiError } from '../ReviewApi'
import { createFixtureApi } from './createFixtureApi'

const NOW = new Date('2026-11-19T07:00:00Z')

function api(user?: 'truongphong' | 'canbo') {
  return createFixtureApi({ now: () => NOW, latencyMs: 0, user })
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise
  } catch (error) {
    if (error instanceof ApiError) return error
    throw error
  }
  throw new Error('expected the call to fail')
}

describe('sessions', () => {
  it('refuses a wrong password with 401', async () => {
    expect((await failure(api().login('truongphong', 'sai'))).status).toBe(401)
  })

  it('knows the account after login and forgets it after logout', async () => {
    const fixture = api()
    expect((await failure(fixture.me())).status).toBe(401)
    const account = await fixture.login('truongphong', 'demo')
    expect(account.role).toBe('authority')
    expect((await fixture.me()).username).toBe('truongphong')
    await fixture.logout()
    expect((await failure(fixture.me())).status).toBe(401)
  })
})

describe('review', () => {
  it('approves a pending case with the plate normalised, taken from the OCR when it equals a read text', async () => {
    const fixture = api('truongphong')
    const pending = (await fixture.cases({ status: 'pending' })).items.find((c) => c.ocr_status === 'read')!
    const approved = await fixture.approve(pending.id, { plate: pending.ocr_text!.toLowerCase(), notes: null })
    expect(approved.status).toBe('approved')
    expect(approved.plate).toBe(pending.ocr_text)
    expect(approved.plate_source).toBe('ocr')
    expect(approved.reviewer?.full_name).toBe('Nguyễn Văn An')
  })

  it('answers 409 to a second approval', async () => {
    const fixture = api('truongphong')
    const pending = (await fixture.cases({ status: 'pending' })).items[0]
    await fixture.approve(pending.id, { plate: '30A12345' })
    expect((await failure(fixture.approve(pending.id, { plate: '30A12345' }))).status).toBe(409)
  })

  it('deletes the evidence of a rejected case', async () => {
    const fixture = api('truongphong')
    const pending = (await fixture.cases({ status: 'pending' })).items[0]
    const rejected = await fixture.reject(pending.id, { reason: 'Không vi phạm' })
    expect(rejected.status).toBe('rejected')
    expect(rejected.evidence).toEqual({ deleted: true, clip_url: null, frames: [], plate_url: null })
    expect(rejected.thumbnail_url).toBeNull()
  })

  it('lets only the authority review', async () => {
    const fixture = api('canbo')
    const pending = (await fixture.cases({ status: 'pending' })).items[0]
    expect((await failure(fixture.approve(pending.id, { plate: '30A12345' }))).status).toBe(403)
  })
})

describe('register and decisions', () => {
  it('finds the owner of an approved case, or says it is not found', async () => {
    const fixture = api('truongphong')
    const approved = (await fixture.cases({ status: 'approved' })).items
    const lookups = await Promise.all(approved.map((c) => fixture.owner(c.id)))
    expect(lookups.some((l) => l.found && l.owner && l.vehicle && l.fine_rule)).toBe(true)
    expect(lookups.some((l) => !l.found && l.owner === null)).toBe(true)
  })

  it('refuses an amount outside the legal range with 422', async () => {
    const fixture = api('truongphong')
    const ready = await readyCase(fixture)
    expect((await failure(fixture.issueDecision(ready.caseId, { amount: ready.max + 1 }))).status).toBe(422)
  })

  it('issues the next number of the year, with the amount in words, and marks the case decided', async () => {
    const fixture = api('truongphong')
    const ready = await readyCase(fixture)
    const before = (await fixture.decisions()).total
    const decision = await fixture.issueDecision(ready.caseId, { amount: 19_000_000 })
    expect(decision.number).toBe(`${before + 1}/QĐ-XPHC`)
    expect(decision.amount_in_words).toBe('Mười chín triệu đồng')
    expect(decision.demo_notice).toBe('BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ')
    expect((await fixture.getCase(ready.caseId)).status).toBe('decided')
  })

  it("tells an officer that a case's decision was issued, never its number or amount", async () => {
    const issued = (await api('canbo').caseEvents(7)).filter((event) => event.kind === 'decision_issued')
    expect(issued.map((event) => event.data)).toEqual([{}])
    expect((await api('truongphong').caseEvents(7)).find((event) => event.kind === 'decision_issued')?.data).toHaveProperty('number')
  })
})

describe('lists and figures', () => {
  it('filters cases by status', async () => {
    const page = await api('canbo').cases({ status: 'rejected' })
    expect(page.items.length).toBeGreaterThan(0)
    expect(page.items.every((c) => c.status === 'rejected')).toBe(true)
  })

  it('gives decision figures to the authority only', async () => {
    expect((await api('canbo').stats()).decisions).toBeNull()
    expect((await api('truongphong').stats()).decisions?.count).toBeGreaterThan(0)
  })

  it('counts the last 14 days, oldest first', async () => {
    const days = (await api('canbo').stats()).cases_per_day
    expect(days).toHaveLength(14)
    expect(days[13].date).toBe('2026-11-19')
  })
})

async function readyCase(fixture: ReturnType<typeof api>) {
  for (const c of (await fixture.cases({ status: 'approved' })).items) {
    const lookup = await fixture.owner(c.id)
    if (lookup.found && lookup.fine_rule && lookup.fine_rule.violation_type === 'red_light' && lookup.vehicle?.vehicle_type === 'car') {
      return { caseId: c.id, max: lookup.fine_rule.max_amount }
    }
  }
  throw new Error('the fixture needs an approved red-light car case found in the register')
}
