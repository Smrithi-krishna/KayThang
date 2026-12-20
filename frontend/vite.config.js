import process from 'node:process'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig, loadEnv } from 'vite'

function requireHttpsOrigin(name, value) {
  let url
  try {
    url = new URL(value)
  } catch {
    throw new Error(`${name} must be a valid HTTPS origin for production builds.`)
  }

  if (
    url.protocol !== 'https:'
    || !url.hostname
    || url.username
    || url.password
    || url.pathname !== '/'
    || url.search
    || url.hash
  ) {
    throw new Error(`${name} must be a valid HTTPS origin for production builds.`)
  }
}

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), 'VITE_'), ...process.env }

  if (mode === 'production') {
    const apiUrl = env.VITE_API_URL?.trim()
    const supabaseUrl = env.VITE_SUPABASE_URL?.trim()
    const supabaseKey = (
      env.VITE_SUPABASE_PUBLISHABLE_KEY
      || env.VITE_SUPABASE_ANON_KEY
    )?.trim()

    if (!apiUrl || !supabaseUrl || !supabaseKey) {
      throw new Error(
        'Production builds require VITE_API_URL, VITE_SUPABASE_URL, '
        + 'and a public Supabase publishable or anon key.',
      )
    }

    requireHttpsOrigin('VITE_API_URL', apiUrl)
    requireHttpsOrigin('VITE_SUPABASE_URL', supabaseUrl)
  }

  return {
    plugins: [react(), tailwindcss()],
  }
})
