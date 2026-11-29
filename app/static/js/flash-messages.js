document.addEventListener("DOMContentLoaded", () => {
  const messages = document.querySelectorAll(".flash-message");

  messages.forEach((msg) => {
    // 关闭按钮自己处理点击：Bootstrap 不可用时 data-bs-dismiss 不会生效
    const closeBtn = msg.querySelector(".flash-close");
    if (closeBtn) {
      closeBtn.addEventListener("click", () => msg.remove());
    }

    setTimeout(() => {
      msg.classList.add("fade-out");
      msg.addEventListener(
        "transitionend",
        () => {
          msg.remove();
        },
        { once: true }
      ); // 防止触发多次
    },6000); // 自动消失时间
  });
});