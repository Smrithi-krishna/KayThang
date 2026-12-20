const configuredApiUrl = import.meta.env.VITE_API_URL?.trim()

export const API_BASE_URL = (
  configuredApiUrl || 'http://localhost:8000'
).replace(/\/+$/, '')
export const hasConfiguredApiUrl = Boolean(configuredApiUrl)

export class ApiRequestError extends Error {
  constructor(message, statusCode = 0) {
    super(message)
    this.name = 'ApiRequestError'
    this.statusCode = statusCode
  }
}

export async function requestApi(path, options = {}) {
  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, options)
  } catch {
    throw new ApiRequestError('Could not reach the publication service. Check your connection and try again.')
  }

  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const detail = typeof payload?.detail === 'string' ? payload.detail : ''
    throw new ApiRequestError(
      detail || `The publication service returned an error (${response.status}).`,
      response.status,
    )
  }

  if (response.status === 204) {
    return null
  }

  try {
    return await response.json()
  } catch {
    throw new ApiRequestError('The publication service returned an invalid response.', response.status)
  }
}
