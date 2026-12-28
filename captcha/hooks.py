"""What the CAPTCHA app adds to the framework (grunt.captcha)."""

from grunt.metadata.dynamic_options import register_option_provider

lazy from captcha.places import mode_options, provider_options

captcha_providers = [
    "captcha.providers.altcha.Altcha",
    "captcha.providers.siteverify.Turnstile",
    "captcha.providers.siteverify.HCaptcha",
]
captcha_policy = "captcha.policy.SitePolicy"

doc_events = {
    "CaptchaSettings": {"after_read": ["captcha.places.on_read"]},
}

# Challenges are for guests, several forms and retries at a time, and offices
# share an address: wider than the anonymous 30 a minute, yet not free to flood.
rate_limits: dict[str, int] = {"/api/v1/app/captcha/altcha/challenge": 60}

# Choices of the settings form, read when the form asks: other apps add providers.
register_option_provider("captcha.provider", lambda: provider_options())
register_option_provider("captcha.mode", lambda: mode_options())
