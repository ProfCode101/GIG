// React hooks: they hold the state (lists, counts, errors) and call api.ts.
// Components only draw what a hook gives them and call its functions on clicks.
//
//   useUnreadCount             -> the bell's red number
//   useNotificationFeed        -> a list of notifications (bell dropdown and /notifications page)
//   useNotificationPreferences -> the email switches
import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'
import {
  getNotifications,
  getPreferences,
  getUnreadCount,
  markAllNotificationsRead,
  markNotificationRead,
  PAGE_SIZE,
  togglePin,
  updatePreference,
} from './api'
import type { AppNotification, NotificationPreference } from './types'

const POLL_MS = 30_000 // how often the bell asks the server for new notifications
// Name of a browser event used to keep the bell and the page list in step (see announce below).
const CHANGED = 'gig:notifications-changed'

/** Tell every mounted bell and list that the unread count changed (e.g. after marking read). */
function announce(unreadCount: number) {
  window.dispatchEvent(new CustomEvent<number>(CHANGED, { detail: unreadCount }))
}

function onAnnounce(listener: (unreadCount: number) => void) {
  const handler = (event: Event) => listener((event as CustomEvent<number>).detail)
  window.addEventListener(CHANGED, handler)
  return () => window.removeEventListener(CHANGED, handler)
}

/** The bell's number: loaded on mount, refreshed every 30 s, when the tab regains focus, and on changes. */
export function useUnreadCount(enabled: boolean) {
  const [count, setCount] = useState(0)

  useEffect(() => {
    if (!enabled) return // signed out: no requests
    // AbortController cancels a request that is still running when a newer one starts.
    let request = new AbortController()
    const refresh = () => {
      request.abort()
      request = new AbortController()
      getUnreadCount(request.signal)
        .then((reply) => setCount(reply.unread_count))
        .catch(() => {}) // the bell keeps its last number; the page shows real errors
    }
    refresh()
    const timer = window.setInterval(refresh, POLL_MS)
    const onFocus = () => document.visibilityState === 'visible' && refresh()
    document.addEventListener('visibilitychange', onFocus)
    const stopListening = onAnnounce(setCount)
    // Cleanup: React runs this when the bell disappears, so timers and listeners stop.
    return () => {
      request.abort()
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', onFocus)
      stopListening()
    }
  }, [enabled])

  return enabled ? count : 0
}

type FeedState = {
  items: AppNotification[]
  total: number
  unreadCount: number
  loading: boolean
  loadingMore: boolean
  error: string
}

const emptyFeed: FeedState = { items: [], total: 0, unreadCount: 0, loading: true, loadingMore: false, error: '' }

/** A page of notifications with "load more", mark-read actions and live unread counts. */
export function useNotificationFeed({ unreadOnly = false, limit = PAGE_SIZE, enabled = true } = {}) {
  const [state, setState] = useState<FeedState>(emptyFeed)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!enabled) return
    const request = new AbortController()
    // A different filter is a different list: don't show the old items while the new ones load.
    setState((previous) => ({ ...emptyFeed, unreadCount: previous.unreadCount }))
    getNotifications({ unreadOnly, limit }, request.signal)
      .then((page) => {
        setState({ items: page.items, total: page.total, unreadCount: page.unread_count, loading: false, loadingMore: false, error: '' })
        announce(page.unread_count) // bring the bell up to date too
      })
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setState((previous) => ({ ...previous, loading: false, error: errorMessage(cause) }))
      })
    return () => request.abort()
  }, [enabled, unreadOnly, limit, reloadKey])

  // Keep this list's count in step with the bell (and other lists).
  useEffect(() => onAnnounce((unreadCount) => setState((previous) => ({ ...previous, unreadCount }))), [])

  // Changing reloadKey re-runs the loading effect above, which fetches the first page again.
  const reload = useCallback(() => setReloadKey((value) => value + 1), [])

  // "Load more": fetch the next page (offset = how many we already have) and append it,
  // skipping any notification already in the list.
  const loadMore = useCallback(async () => {
    setState((previous) => ({ ...previous, loadingMore: true, error: '' }))
    try {
      const page = await getNotifications({ unreadOnly, limit, offset: state.items.length })
      setState((previous) => ({
        ...previous,
        items: [...previous.items, ...page.items.filter((item) => !previous.items.some((known) => known.id === item.id))],
        total: page.total,
        unreadCount: page.unread_count,
        loadingMore: false,
      }))
    } catch (cause) {
      setState((previous) => ({ ...previous, loadingMore: false, error: errorMessage(cause) }))
    }
  }, [unreadOnly, limit, state.items.length])

  // Optimistic update: show it as read immediately, then tell the server.
  // The server's reply gives the new unread count, which is announced to the bell.
  const markRead = useCallback(async (id: string) => {
    setState((previous) => ({
      ...previous,
      items: previous.items.map((item) => (item.id === id ? { ...item, is_read: true } : item)),
    }))
    try {
      announce((await markNotificationRead(id)).unread_count)
    } catch (cause) {
      setState((previous) => ({ ...previous, error: errorMessage(cause) }))
    }
  }, [])

  // Pin/unpin: ask the server, then reload, because the server decides the new order
  // (pinned first). On error (e.g. 409 "up to 3") the message is shown above the list.
  const pin = useCallback(async (id: string) => {
    try {
      await togglePin(id)
      reload() // the server decides the order, so fetch the list again
    } catch (cause) {
      setState((previous) => ({ ...previous, error: errorMessage(cause) })) // shows the "up to 3" message
    }
  }, [reload])

  const markAllRead = useCallback(async () => {
    try {
      const reply = await markAllNotificationsRead()
      setState((previous) => ({ ...previous, items: previous.items.map((item) => ({ ...item, is_read: true })) }))
      announce(reply.unread_count)
    } catch (cause) {
      setState((previous) => ({ ...previous, error: errorMessage(cause) }))
    }
  }, [])

  // Everything a component can use: the state plus the actions.
  return { ...state, hasMore: state.items.length < state.total, reload, loadMore, markRead, markAllRead, pin }
}

/** Email preferences, saved one switch at a time. */
export function useNotificationPreferences() {
  const [items, setItems] = useState<NotificationPreference[] | null>(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState<string | null>(null)
  const [savedType, setSavedType] = useState<string | null>(null)

  useEffect(() => {
    const request = new AbortController()
    getPreferences(request.signal)
      .then((reply) => setItems(reply.items))
      .catch((cause: unknown) => !request.signal.aborted && setError(errorMessage(cause)))
    return () => request.abort()
  }, [])

  // Flip one switch: show the change at once, save it, and flip it back if saving fails.
  const toggle = useCallback(async (type: string, emailEnabled: boolean) => {
    setSaving(type)
    setSavedType(null)
    setError('')
    setItems((previous) => previous?.map((item) => (item.type === type ? { ...item, email_enabled: emailEnabled } : item)) ?? null)
    try {
      setItems((await updatePreference(type, emailEnabled)).items)
      setSavedType(type)
    } catch (cause) {
      setItems((previous) => previous?.map((item) => (item.type === type ? { ...item, email_enabled: !emailEnabled } : item)) ?? null)
      setError(errorMessage(cause))
    } finally {
      setSaving(null)
    }
  }, [])

  return { items, error, saving, savedType, toggle }
}
