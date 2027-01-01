import { afterEach, expect, test, vi } from 'vitest'
import { submitTake, type Take } from '../../src/data/practice'
import { example, selectPart } from '../../src/domain/practice'

const take: Take = {
  id: '1'.repeat(32), file: new File(['sample'], 'take.wav'), mode: 'mic',
  selection: { score: { ...example, id: '2'.repeat(32), revision: 4 }, part: selectPart(example) },
}
afterEach(() => vi.unstubAllGlobals())

test('응답을 잃었을 때 이미 접수된 녹음을 다시 보내지 않는다', async () => {
  const request = vi.fn().mockRejectedValueOnce(new Error('lost')).mockResolvedValueOnce(Response.json({ status: 'running' }))
  vi.stubGlobal('fetch', request)
  const first = await submitTake(take)
  expect(first.requestId).toBe(take.id)
  expect(first.result).toBeUndefined()
  expect((await submitTake(take, first.requestId)).result).toContain(take.id)
  expect(request).toHaveBeenCalledTimes(2)
  expect(request.mock.calls[1]![1].body).toBeUndefined()
})

test('업로드 단계가 실패한 경우에만 점검 번호를 바꾼다', async () => {
  const request = vi.fn().mockResolvedValueOnce(Response.json({ status: 'failed', stage: 'uploading' }))
    .mockImplementationOnce((_: string, options: { body: FormData }) => Response.json({ id: options.body.get('request_id') }))
  vi.stubGlobal('fetch', request)
  const result = await submitTake(take, take.id)
  expect(result.result).toContain('#/records/' + take.selection.score.id + '/')
  expect(result.result).not.toContain(take.id)
  expect(request).toHaveBeenCalledTimes(2)
})
