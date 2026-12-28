/** hCaptcha (captcha/providers/siteverify.py). */
import { loadScript } from './script.js'

const API = 'https://js.hcaptcha.com/1/api.js?render=explicit&recaptchacompat=off'

export async function mount(element, { sitekey, lang }) {
  await loadScript(`${API}&hl=${encodeURIComponent(lang)}`)
  const { hcaptcha } = globalThis
  const id = hcaptcha.render(element, { sitekey })

  return {
    token: async () => hcaptcha.getResponse(id) || null,
    reset: () => hcaptcha.reset(id),
    destroy: () => hcaptcha.remove(id),
  }
}
