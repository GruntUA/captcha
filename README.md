# CAPTCHA

CAPTCHA providers for the Grunt framework and their settings. The framework knows
where to ask (sign-in, registration, password recovery, emailed codes, forms of
other apps) and does the check; this app supplies the widget and the answer.

| Provider | Runs | Needs |
|---|---|---|
| ALTCHA | on your server; the browser does a short calculation | a site opened over HTTPS |
| Cloudflare Turnstile | at Cloudflare | a site key and a secret key |
| hCaptcha | at hCaptcha | a site key and a secret key |

## Setup

```bash
grunt app install captcha
```

Then **Settings → CAPTCHA**: choose a provider and, for each place, when to ask.
Nothing asks until a provider is chosen.

- With Turnstile or hCaptcha, a Content-Security-Policy set in System Settings has
  to allow their hosts; saving warns when it does not.
- While a provider is unreachable, sign-in works without CAPTCHA (account lockout and
  rate limits still apply); the other places refuse.
- Locked out? `grunt captcha disable --site <site>` turns CAPTCHA off and keeps the keys.
- With several web workers, configure Redis: without it each worker could accept one
  ALTCHA solution once.

ALTCHA stops plain scripts and makes bulk spam expensive. It does not stop a bot
that drives a real browser.

## A provider of your own

Subclass `grunt.captcha.base.CaptchaProvider` in your app and list it in `hooks.py`
as `captcha_providers`; it appears in the settings. `needs` names fields of
CaptchaSettings, whose values arrive in `self.settings`.

## Tests

```bash
cd apps/captcha && ../grunt/.venv/bin/python -m pytest
```
