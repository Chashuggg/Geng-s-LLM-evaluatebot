// cnsa引入移动头部组件-防止项目中内部嵌套iframe重新渲染移动头部组件
if (window.parent.frames.length === 0 &&(window.location.pathname.includes('cnsa') || window.location.pathname.includes('esa-console'))) {
  const divElement = document.createElement('div')
  divElement.setAttribute('id', 'commonHeader')
  // divElement.setAttribute('class', 'commonHeader')
  const targetElement = document.getElementById('app')
  targetElement.parentNode.insertBefore(divElement, targetElement)
}