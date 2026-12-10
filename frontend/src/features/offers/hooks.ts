import { useCallback, useEffect, useState } from 'react'
import { getOffer, listOffers } from './api'
import type { OfferDetail, OfferFilter, OfferListResponse } from './types'

const pageSize = 20
const emptyOffers: OfferListResponse = { items: [], total: 0, limit: pageSize, offset: 0 }

export function useOffers() {
  const [offers, setOffers] = useState(emptyOffers)
  const [status, setStatus] = useState<OfferFilter>('all')
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    listOffers(status, pageSize, offset)
      .then((result) => {
        if (active) setOffers(result)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setOffers(emptyOffers)
          setError(requestError instanceof Error ? requestError.message : 'Unable to load your offers.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [status, offset, refreshKey])

  const setStatusFilter = useCallback((nextStatus: OfferFilter) => {
    setLoading(true)
    setError('')
    setOffset(0)
    setStatus(nextStatus)
  }, [])

  const setPageOffset = useCallback((nextOffset: number) => {
    setLoading(true)
    setError('')
    setOffset(nextOffset)
  }, [])

  const refresh = useCallback(() => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }, [])

  return { offers, status, setStatus: setStatusFilter, offset, setOffset: setPageOffset, pageSize, loading, error, refresh }
}

export function useOfferDetail(offerId: string) {
  const [offer, setOffer] = useState<OfferDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getOffer(offerId)
      .then((result) => {
        if (active) setOffer(result)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setOffer(null)
          setError(requestError instanceof Error ? requestError.message : 'Unable to load offer details.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [offerId])

  return { offer, loading, error }
}
