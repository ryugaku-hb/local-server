/**
 * 全局提示（flash）：
 * 1) 服务端 flash 渲染出来的 .flash-message：页面进来时接管收起逻辑；
 * 2) 不重载页面的操作（比如删除文件）调用 window.showToast 现造一个同款。
 * 两条路径共用同一套倒计时与样式，外观、动效、悬停暂停完全一致。
 *
 * 进度条走完 = 提示消失，两者必须同步，所以时长写在脚本里由 CSS 动画跟进：
 * - 悬停时停表（进度条暂停，读长文案不会被抢走）；
 * - 移开后重新给 2 秒，避免刚看完就闪走；
 * - 关闭按钮立即收起，不等倒计时。
 */
(() => {
  const VISIBLE_MS = 6000;
  const RESUME_MS = 2000;
  const LEAVE_MS = 220; // 与 CSS 里 .is-leaving 的过渡时长一致

  // 图标与服务端模板里的形状一致：成功打勾、失败叉、警告叹号、其余信息点
  const ICONS = {
    success:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m4.5 12.5 5 5L19.5 7"/></svg>',
    danger:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6.5 6.5 11 11"/><path d="m17.5 6.5-11 11"/></svg>',
    warning:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5v6.5"/><path d="M12 17v.2"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 11v6"/><path d="M12 7.2v.2"/></svg>',
    close:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m7 7 10 10"/><path d="m17 7-10 10"/></svg>',
  };

  /** 给一条提示挂上倒计时、关闭按钮与悬停暂停 */
  function bind(message) {
    const close = message.querySelector(".flash-close");
    const bar = message.querySelector(".flash-bar");
    let timer = 0;

    const remove = () => {
      window.clearTimeout(timer);
      message.classList.add("is-leaving");
      // 等淡出动画结束再摘节点，避免直接移除造成视觉跳变
      window.setTimeout(() => message.remove(), LEAVE_MS);
    };

    const start = (delay) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(remove, delay);
    };

    close?.addEventListener("click", remove);

    message.addEventListener("mouseenter", () => {
      window.clearTimeout(timer);
      if (bar) bar.style.animationPlayState = "paused";
    });

    message.addEventListener("mouseleave", () => {
      if (bar) bar.style.animationPlayState = "running";
      start(RESUME_MS);
    });

    start(VISIBLE_MS);
  }

  /** 按服务端模板同样的结构拼一条提示 */
  function build(category, text) {
    const toast = document.createElement("div");
    toast.className = "flash-message flash-" + category;
    toast.setAttribute("role", "alert");

    const icon = document.createElement("span");
    icon.className = "flash-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.innerHTML = ICONS[category] || ICONS.info;

    const body = document.createElement("p");
    body.className = "flash-text";
    body.textContent = text;

    const close = document.createElement("button");
    close.type = "button";
    close.className = "flash-close";
    close.setAttribute("aria-label", "关闭提示");
    close.innerHTML = ICONS.close;

    const bar = document.createElement("span");
    bar.className = "flash-bar";
    bar.setAttribute("aria-hidden", "true");

    toast.append(icon, body, close, bar);
    return toast;
  }

  /** 找到浮层容器；局部刷新前页面上可能没有，就地补一个 */
  function container() {
    let el = document.querySelector(".flash-container");
    if (!el) {
      el = document.createElement("div");
      el.className = "flash-container";
      document.body.append(el);
    }
    return el;
  }

  /**
   * 前端直接弹一条提示，与服务端 flash 同款。
   *
   * @param {"success"|"danger"|"warning"} category - 决定配色与图标。
   * @param {string} text - 提示文案。
   */
  window.showToast = function (category, text) {
    if (!text) return;
    const toast = build(category, text);
    container().append(toast);
    bind(toast);
  };

  document.addEventListener("DOMContentLoaded", () => {
    for (const message of document.querySelectorAll(".flash-message")) bind(message);
  });
})();
