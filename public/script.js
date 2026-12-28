const loading = new Map()

/** Load a provider's own script once per page; a failed one can be tried again. */
export function loadScript(url) {
  if (!loading.has(url)) {
    loading.set(url, new Promise((resolve, reject) => {
      const script = Object.assign(document.createElement('script'), { src: url, async: true })
      script.onload = resolve
      script.onerror = () => {
        loading.delete(url)
        script.remove()
        reject(new Error(`${url} did not load`))
      }
      document.head.append(script)
    }))
  }
  return loading.get(url)
}
