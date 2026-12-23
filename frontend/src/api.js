export async function api(path, { method = 'GET', body } = {}) {
  const headers = method === 'GET' ? {} : { 'X-HRMS-Request': '1' }
  let data = body
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    data = JSON.stringify(body)
  }
  let response
  try {
    response = await fetch(`/api${path}`, { method, headers, body: data, credentials: 'same-origin' })
  } catch {
    throw new Error('Could not reach the HRMS server. Check that the backend is running.')
  }
  if (response.status === 204) return null
  const json = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = json?.detail
    let message = typeof detail === 'string' ? detail : 'The request failed. Please try again.'
    if (Array.isArray(detail)) {
      message = detail.map(item => {
        const field = item.loc?.slice(1).filter(part => typeof part === 'string').join(' ').replaceAll('_', ' ')
        return `${field ? `${field}: ` : ''}${item.msg.replace(/^Value error, /, '')}`
      }).join(' ')
    } else if (!json && response.status >= 500) {
      message = 'Could not connect to the HRMS backend. Check that it is running.'
    }
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  if (!json) throw new Error('The HRMS server returned an unreadable response.')
  return json
}
