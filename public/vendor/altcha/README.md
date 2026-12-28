The `altcha` npm package 3.9.2 (MIT, https://github.com/altcha-org/altcha), unchanged files of its `dist/`:

| Here | There |
|---|---|
| `altcha.min.js`, `altcha.css` | `external/` - styles and worker apart, so a Content-Security-Policy needs no `blob:` or inline styles |
| `pbkdf2.js` | `workers/` |
| `uk.js` | `i18n/` |

To update: `npm pack altcha@<version>`, copy the same files, change the version here, and check a sign-in page in a browser.
