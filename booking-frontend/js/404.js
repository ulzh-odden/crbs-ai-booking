/* 404 页：只渲染公共顶栏与页脚，保持与其他页面一致（实验十三：先校验登录态快照） */
(function () {
  'use strict';
  document.addEventListener('DOMContentLoaded', async function () {
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用', 'error');
    }
    UI.renderHeader('');
    UI.renderFooter();
  });
})();
