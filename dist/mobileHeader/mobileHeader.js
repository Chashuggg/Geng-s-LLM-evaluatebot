// cnsa引入移动头部组件
if (window.parent.frames.length === 0 && (window.location.pathname.includes('cnsa') || window.location.pathname.includes('esa-console'))) {
  const linkDom = document.createElement('link')
  linkDom.setAttribute('rel', 'stylesheet')
  linkDom.setAttribute('href', 'https://ecloud.eos-guangzhou-1.cmecloud.cn/common-statics/basic-dist/consoleHeader/consoleHeader.css')
  const list = document.getElementsByTagName('title')[0]
  list.after(linkDom)
  const scriptDom = document.createElement('script')
  scriptDom.setAttribute('src', 'https://ecloud.eos-guangzhou-1.cmecloud.cn/common-statics/basic-dist/consoleHeader/index.js')
  document.getElementsByTagName('body')[0].appendChild(scriptDom)
  scriptDom.onload = () => {
    let timer = null
    timer = setInterval(() => {
      // console.log('我在加载移动头部时进入定时了')
      if(!document.getElementById('commonHeader')?.querySelector('#console-header-container')) {
        handleEmitFn()
      } else {
        clearInterval(timer)
        timer = null
      }
    }, 100);
  }

  function handleEmitFn() {
    window.eventBus.$emit('supportPools', ['CIDC-RP-00'])
    window.eventBus.$emit('env', 'test')
    // 增加回调事件，返回poolId
    window.eventBus.$on('refreshCallback', (params) => {
      // console.log(params.poolId)
    })
    setTimeout(() => {
      window.eventBus.$emit('showFloating', true)
    }, 500)
  }
}
