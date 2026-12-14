import { startCheckout } from '../payments/api'
import { useEffect, useRef, useState } from 'react'
import { ApiError, errorMessage } from '../../shared/api/apiClient'
import { getAccessToken } from '../../shared/api/authToken'
import { createTask, getTaskOptions, getTaskPostingAccount } from './api'
import type { CreatedTask, CreateTaskRequest, TaskOptions } from './types'

type TaskSetup =
  | { status: 'loading' | 'signed_out' | 'client_required' }
  | { status: 'error'; message: string }
  | { status: 'ready'; options: TaskOptions }

export function useTaskSetup() {
  const token = getAccessToken()
  const [state, setState] = useState<TaskSetup>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!token) return

    const request = new AbortController()
    const { signal } = request

    async function load() {
      try {
        const account = await getTaskPostingAccount(signal)
        if (signal.aborted) return
        if (!account.roles.includes('client')) {
          setState({ status: 'client_required' })
          return
        }
        const options = await getTaskOptions(signal)
        if (!signal.aborted) setState({ status: 'ready', options })
      } catch (error) {
        if (signal.aborted) return
        setState(error instanceof ApiError && error.status === 401
          ? { status: 'signed_out' }
          : { status: 'error', message: errorMessage(error) })
      }
    }

    void load()
    return () => request.abort()
  }, [attempt, token])

  function retry() {
    setState({ status: 'loading' })
    setAttempt((value) => value + 1)
  }

  return { state: token ? state : { status: 'signed_out' as const }, retry }
}

type TaskPost =
  | { status: 'idle' | 'submitting' }
  | { status: 'error'; message: string; signIn: boolean }
  | { status: 'checkout_error'; task: CreatedTask; message: string }

export function useCreateTask() {
  const [post, setPost] = useState<TaskPost>({ status: 'idle' })
  const posting = useRef(false)
  const createdTask = useRef<CreatedTask | null>(null)

  async function submit(request?: CreateTaskRequest) {
    if (posting.current) return
    posting.current = true
    setPost({ status: 'submitting' })
    try {
      if (!createdTask.current) {
        if (!request) return
        createdTask.current = await createTask(request)
      }
      const checkout = await startCheckout(createdTask.current.id)
      window.location.assign(checkout.checkout_url)
    } catch (error) {
      if (createdTask.current) {
        setPost({ status: 'checkout_error', task: createdTask.current, message: errorMessage(error) })
        return
      }
      setPost({
        status: 'error',
        message: errorMessage(error),
        signIn: error instanceof ApiError && error.status === 401,
      })
    } finally {
      posting.current = false
    }
  }

  return { post, submit, retryCheckout: () => submit() }
}
