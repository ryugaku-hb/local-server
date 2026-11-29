// 长文件名在窄屏会被省略号截断，只剩开头几个字。
//
// 这里量出「被藏起来多少」，写进 CSS 变量；悬停或键盘聚焦时由 app.css
// 里的 keyframes 横向滚一遍，松手就停在原处，不改变表格布局。
// 局部刷新会整块替换文件区，所以用 MutationObserver 跟进新插入的行。

(() => {
  const SPEED = 40; // px/秒，太快看不清，太慢等得烦
  const MIN_MS = 1400;
  const MAX_MS = 5200;

  /**
   * 量一个文件名是否溢出；溢出就记下距离与时长。
   *
   * @param {HTMLAnchorElement} link - .file-name 链接。
   */
  function measure(link) {
    const overflow = link.scrollWidth - link.clientWidth;
    // 1px 以内是亚像素误差，不值得滚
    if (overflow <= 1) {
      link.classList.remove("is-clipped");
      link.style.removeProperty("--scroll-shift");
      link.style.removeProperty("--scroll-duration");
      return;
    }

    const duration = Math.min(MAX_MS, Math.max(MIN_MS, Math.round((overflow / SPEED) * 1000)));
    link.style.setProperty("--scroll-shift", overflow + "px");
    link.style.setProperty("--scroll-duration", duration + "ms");
    link.classList.add("is-clipped");
  }

  function scan() {
    document.querySelectorAll(".file-name").forEach(measure);
  }

  // 字体加载完成前量到的宽度会偏小，补测一次
  window.addEventListener("load", scan);
  window.addEventListener("resize", scan);

  new MutationObserver((records) => {
    const added = records.some((record) =>
      Array.from(record.addedNodes).some(
        (node) =>
          node.nodeType === 1 &&
          (node.matches?.(".file-name") || node.querySelector?.(".file-name"))
      )
    );
    if (added) scan();
  }).observe(document.body, { childList: true, subtree: true });

  scan();
})();
