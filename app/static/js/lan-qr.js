/**
 * 局域网地址二维码：顶栏的小按钮打开原生 dialog，Esc / 关闭按钮 / 点遮罩都能关。
 * 二维码图片本身由 /qr/lan.svg 在服务端生成，不依赖外网。
 */
(() => {
  const dialog = document.getElementById("lan-qr-dialog");
  const open = document.getElementById("lan-qr-open");
  const close = document.getElementById("lan-qr-close");
  if (!dialog || !open) return;

  open.addEventListener("click", () => {
    if (!dialog.open) dialog.showModal();
  });

  close?.addEventListener("click", () => dialog.close());

  // dialog 铺满视口时，点卡片外面就是点 dialog 本身
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
})();
