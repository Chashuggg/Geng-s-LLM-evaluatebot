if (window.self !== window.top) {
  window.addEventListener('message', e => {
    const data = e.data
    const inputWrapper = document.getElementsByClassName('input-wrapper')[0]
    if (data.source === 'panguIframe') {
      if (inputWrapper) {
        inputWrapper.innerHTML = data.message
      } else {
        localStorage.setItem('gptCorpusValue', JSON.stringify(e.data))
      }
    }
  }, false)
}
