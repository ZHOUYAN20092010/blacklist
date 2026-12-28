/**
 * 运行环境前缀探测：同一份构建产物跑在直连与 HA ingress 两种入口下。
 * ingress 下必须带 token 前缀，否则请求打到 HA Core 根上会 404。
 */
export const INGRESS_PREFIX = (() => {
  const matched = location.pathname.match(/^\/api\/hassio_ingress\/[^/]+/)
  return matched ? matched[0] : ''
})()
