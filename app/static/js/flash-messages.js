/**
 * 全局提示（flash）的收起逻辑：6 秒后自动消失，也可以手动关闭。
 *
 * 进度条走完 = 提示消失，两者必须同步，所以时长写在脚本里由 CSS 动画跟进：
 * - 悬停时停表（进度条暂停，读长文案不会被抢走）；
 * - 移开后重新给 2 秒，避免刚看完就闪走；
 * - 关闭按钮立即收起，不等倒计时。
 */
document.addEventListener("DOMContentLoaded", () => {
  const VISIBLE_MS = 6000;
  const RESUME_MS = 2000;
  const LEAVE_MS = 220; // 与 CSS 里 .is-leaving 的过渡时长一致

  for (const message of document.querySelectorAll(".flash-message")) {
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
});
