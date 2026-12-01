# 霓虹玻璃登录页美术分层

素材由用户提供，2026-12-01 授权接入产品。原文件位于用户的 `OC/logo/极光分层` 目录。

- landscape.png：去除标题和枫叶后的星云地面背景，2352×1008。
- maple.png：透明枫叶，原文件 maple_logo_rgba_3216x1376.png。
- wordmark.png：透明品牌文字，原文件 maple_brand_text_layer.png。
- glow.png：黑底星云叠加层，原文件 nebula_glow_overlay_3216x1376.png。

保留原始像素与透明通道。网页使用 CSS 裁切和 SVG viewBox 展示素材有效区域，光效通过品牌透明通道遮罩，未重新生成文字。图片通过构建资源路径引入，支持 /ocap/ 子路径。

当前应用于用户端霓虹玻璃登录页。可选光雾延迟加载；低性能设备或减少动态效果模式使用静态美术，页面不可见时暂停动画。
