// 主题切换：默认跟随系统，手动点过之后按 localStorage 记住的选择走。
// 这个脚本放在 <head> 里同步执行，先把 data-theme 写到 <html> 上，避免首屏闪白。
(function () {
  "use strict";

  var STORAGE_KEY = "local-server-theme";
  var root = document.documentElement;
  var prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  var stored = null;

  try {
    stored = localStorage.getItem(STORAGE_KEY);
  } catch (error) {
    // 隐私模式下读写 localStorage 会抛异常，按系统偏好处理即可
    stored = null;
  }

  var mode = stored === "dark" || stored === "light" ? stored : prefersDark ? "dark" : "light";

  // 一开始就写好属性：CSS 据此切换变量，脚本再慢也不会闪一下浅色
  apply(mode);

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-toggle");
    if (!button) {
      return;
    }
    apply(mode);
    button.addEventListener("click", function () {
      mode = mode === "dark" ? "light" : "dark";
      try {
        localStorage.setItem(STORAGE_KEY, mode);
      } catch (error) {
        // 存不了就只在本次会话生效
      }
      apply(mode);
    });
  });

  /**
   * 把主题写到 <html> 上，并同步按钮的无障碍文案。
   *
   * @param {"light" | "dark"} next 目标主题。
   */
  function apply(next) {
    root.setAttribute("data-theme", next);
    root.setAttribute("data-theme-mode", next);

    var button = document.getElementById("theme-toggle");
    if (!button) {
      return;
    }
    var label = next === "dark" ? "切换到浅色主题" : "切换到深色主题";
    button.setAttribute("aria-label", label);
    button.setAttribute("title", label);
  }
})();
