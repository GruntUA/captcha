/** Cloudflare Turnstile (captcha/providers/siteverify.py). */
import { loadScript } from './script.js'

const API = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
const PATIENCE = 10_000 // it mostly finishes by itself: wait rather than send the visitor back

export async function mount(element, { sitekey, action, lang }) {
  await loadScript(API)
  const { turnstile } = globalThis

  let waiting = [] // token() calls the widget is still working for
  let needsVisitor = false
  const settle = (token) => {
    for (const resolve of waiting) resolve(token)
    waiting = []
  }
  const id = turnstile.render(element, {
    sitekey,
    action,
    language: lang,
    size: 'flexible',
    'response-field': false,
    callback: settle,
    'error-callback': () => settle(null),
    'before-interactive-callback': () => {
      needsVisitor = true
      settle(null)
    },
    'after-interactive-callback': () => { needsVisitor = false },
  })
  if (!id) throw new Error('Turnstile did not render')

  return {
    async token() {
      const token = turnstile.getResponse(id)
      if (token) return token
      if (needsVisitor) return null
      return new Promise((resolve) => {
        waiting.push(resolve)
        setTimeout(() => resolve(null), PATIENCE)
      })
    },
    reset() {
      needsVisitor = false
      turnstile.reset(id)
    },
    destroy() {
      settle(null)
      turnstile.remove(id)
    },
  }
}
