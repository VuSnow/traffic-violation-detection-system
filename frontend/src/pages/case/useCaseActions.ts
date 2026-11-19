import { useMutation, useQueryClient } from '@tanstack/react-query'
import { App } from 'antd'
import { useApi } from '../../api/ApiContext'
import { ApiError } from '../../api/ReviewApi'
import type { Case } from '../../api/types'
import { errorMessage } from '../../lib/errors'

/** Everything that shows a case or counts it, refreshed after the case changes. */
export function useRefreshCase(caseId: number) {
  const queryClient = useQueryClient()
  return (updated?: Case) => {
    if (updated) queryClient.setQueryData(['case', caseId], updated)
    else queryClient.invalidateQueries({ queryKey: ['case', caseId] })
    for (const key of [['cases'], ['stats'], ['case-events', caseId], ['owner', caseId], ['segment'], ['decisions']]) {
      queryClient.invalidateQueries({ queryKey: key })
    }
  }
}

/** The review acts on one case. A 409 means someone else acted first: the case is loaded again. */
export function useCaseActions(caseId: number) {
  const api = useApi()
  const { message } = App.useApp()
  const refresh = useRefreshCase(caseId)
  const options = {
    onSuccess: (updated: Case) => refresh(updated),
    onError: (error: Error) => {
      message.error(errorMessage(error))
      if (error instanceof ApiError && error.status === 409) refresh()
    },
  }
  return {
    approve: useMutation({ mutationFn: (body: { plate: string; notes: string | null }) => api.approve(caseId, body), ...options }),
    reject: useMutation({ mutationFn: (reason: string) => api.reject(caseId, { reason }), ...options }),
    correctPlate: useMutation({ mutationFn: (plate: string) => api.correctPlate(caseId, { plate }), ...options }),
  }
}
