import { useCallback, useEffect, useRef, useState } from 'react'
import { AuthContext } from './authContext.js'
import { isAuthorizedStaff, StaffAccessError } from './staffAccess.js'
import { isSupabaseConfigured, supabase } from './supabaseClient.js'

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const [loading, setLoading] = useState(isSupabaseConfigured)
  const [sessionExpired, setSessionExpired] = useState(false)
  const [initializationError, setInitializationError] = useState('')
  const hadSession = useRef(false)
  const signOutRequested = useRef(false)

  useEffect(() => {
    if (!supabase) {
      return undefined
    }

    let active = true

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (!active) {
        return
      }

      setSession(nextSession)
      if (nextSession) {
        signOutRequested.current = false
        hadSession.current = true
        setSessionExpired(false)
      } else {
        if (event === 'SIGNED_OUT') {
          if (hadSession.current && !signOutRequested.current) {
            setSessionExpired(true)
          }
          signOutRequested.current = false
        }
        hadSession.current = false
      }

      setLoading(false)
    })

    supabase.auth
      .getSession()
      .then(({ data, error }) => {
        if (!active) {
          return
        }

        if (error) {
          setInitializationError('We could not restore your staff session. Please sign in again.')
          setSession(null)
          return
        }

        setSession(data.session)
        hadSession.current = Boolean(data.session)
      })
      .catch(() => {
        if (active) {
          setInitializationError('Unable to reach Supabase to restore your staff session.')
          setSession(null)
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
      subscription.unsubscribe()
    }
  }, [])

  const signOut = useCallback(async () => {
    if (!supabase) {
      throw new Error('Supabase is not configured.')
    }

    signOutRequested.current = true
    try {
      const { error } = await supabase.auth.signOut()
      if (error) {
        throw error
      }

      setSession(null)
      hadSession.current = false
      setSessionExpired(false)
    } catch (error) {
      signOutRequested.current = false
      throw error
    }
  }, [])

  const expireSession = useCallback(async () => {
    setSessionExpired(true)

    if (!supabase) {
      setSession(null)
      hadSession.current = false
      return
    }

    signOutRequested.current = true
    try {
      const { error } = await supabase.auth.signOut({ scope: 'local' })
      if (error) {
        throw error
      }

      setSession(null)
      hadSession.current = false
    } catch (error) {
      signOutRequested.current = false
      setSession(null)
      hadSession.current = false
      throw error
    }
  }, [])

  const signIn = useCallback(async (email, password) => {
    if (!supabase) {
      throw new Error('Supabase is not configured.')
    }

    setInitializationError('')
    const { data, error } = await supabase.auth.signInWithPassword({
      email: email.trim(),
      password,
    })

    if (error) {
      throw error
    }

    if (!data.user || !isAuthorizedStaff(data.user)) {
      try {
        await signOut()
      } catch {
        throw new StaffAccessError(
          'This account is not authorized for staff access. Sign out and try an authorised account.',
        )
      }

      throw new StaffAccessError()
    }

    setSession(data.session)
    hadSession.current = Boolean(data.session)
    setSessionExpired(false)
    return data
  }, [signOut])

  const value = {
    user: session?.user ?? null,
    session,
    loading,
    configured: isSupabaseConfigured,
    sessionExpired,
    initializationError,
    signIn,
    signOut,
    expireSession,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
