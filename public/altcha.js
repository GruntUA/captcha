/**
 * ALTCHA (captcha/providers/altcha.py). The work starts when the visitor turns
 * to the form, so it is usually done by the time they send it.
 */
import './vendor/altcha/altcha.min.js'

const vendor = (file) => new URL(`./vendor/altcha/${file}`, import.meta.url).href
const TRANSLATED = ['uk'] // English is built in

globalThis.$altcha.algorithms.set('PBKDF2/SHA-256', () => new Worker(vendor('pbkdf2.js')))

function loadStyles() {
  const href = vendor('altcha.css')
  if (document.querySelector(`link[href="${href}"]`)) return
  document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href }))
}

export async function mount(element, { challenge, lang }) {
  if (!isSecureContext) throw new Error('ALTCHA needs HTTPS')
  loadStyles()
  if (TRANSLATED.includes(lang)) await import(vendor(`${lang}.js`))

  const widget = document.createElement('altcha-widget')
  widget.setAttribute('challenge', challenge)
  widget.setAttribute('language', TRANSLATED.includes(lang) ? lang : 'en')
  widget.setAttribute('auto', 'onfocus')
  widget.setAttribute('configuration', JSON.stringify({ hideFooter: true, humanInteractionSignature: false }))
  const loaded = new Promise((resolve) => widget.addEventListener('load', resolve, { once: true }))
  element.append(widget)
  await loaded

  let payload = null
  widget.addEventListener('statechange', ({ detail }) => {
    payload = detail.state === 'verified' ? detail.payload : null
  })
  // The page checks for a token itself; the browser's own check of the box
  // would stop the form before token() can do the work.
  const box = widget.querySelector('input[type=checkbox]')
  if (box) box.required = false

  return {
    async token() {
      // The widget tells of a change a moment later: let what is on its way arrive.
      await new Promise((resolve) => setTimeout(resolve))
      if (payload) return payload
      const settled = new Promise((resolve) => {
        widget.addEventListener('statechange', function done({ detail }) {
          if (detail.state === 'verifying') return
          widget.removeEventListener('statechange', done)
          resolve(detail.state === 'verified' ? detail.payload : null)
        })
      })
      if (widget.getState() !== 'verifying') widget.verify()
      return settled
    },
    reset() {
      payload = null
      widget.reset()
    },
    destroy: () => widget.remove(),
  }
}
