// 上传 / 发帖面板：默认收起，只留一行标题，把首屏空间让给下面的列表。
//
// 展开状态记在 sessionStorage：同一次会话里刷新（比如上传后的整页跳转）
// 仍保持用户上次的选择。出错时由页面脚本调 window.openPanel 自动展开，
// 否则行内的错误文字会躺在收起的面板里看不见。

(() => {
  const KEY_PREFIX = "panel:";

  /**
   * 切换展开状态。
   *
   * @param {HTMLElement} panel - 带 data-panel 的卡片。
   * @param {boolean} open - 目标状态。
   * @param {{persist?: boolean, focus?: boolean}} [options] - 是否记状态、是否聚焦首个输入。
   */
  function setOpen(panel, open, options) {
    const opts = options || {};
    panel.dataset.open = open ? "true" : "false";

    const toggle = panel.querySelector(".panel-toggle");
    if (toggle) toggle.setAttribute("aria-expanded", open ? "true" : "false");

    if (opts.persist !== false) {
      try {
        sessionStorage.setItem(KEY_PREFIX + panel.dataset.panel, open ? "1" : "0");
      } catch (error) {
        // 隐私模式下 sessionStorage 可能不可写，忽略即可
      }
    }

    if (open && opts.focus !== false) focusFirst(panel);
  }

  /** 展开后把焦点放到第一个可输入的文本框，省一次点击 */
  function focusFirst(panel) {
    const body = panel.querySelector(".panel-body");
    if (!body) return;
    const target = body.querySelector(
      'textarea, input:not([type="file"]):not([type="hidden"]):not([type="checkbox"]):not([type="radio"])'
    );
    if (!target) return;
    // 等过渡把面板撑开再聚焦，避免浏览器为聚焦而抢滚动
    window.setTimeout(() => target.focus({ preventScroll: true }), 240);
  }

  /** 读取上次的选择；没有记录就按收起算 */
  function preferred(panel) {
    try {
      return sessionStorage.getItem(KEY_PREFIX + panel.dataset.panel) === "1";
    } catch (error) {
      return false;
    }
  }

  /** 页面带着红色/黄色提示回来时（比如上传被拒），直接展开对应面板 */
  function hasProblemFlash() {
    return !!document.querySelector(".flash-message.flash-warning, .flash-message.flash-danger");
  }

  /**
   * 供页面脚本调用：按名字展开某个面板（不记状态，也不抢焦点）。
   *
   * @param {string} name - data-panel 的值。
   */
  window.openPanel = function (name) {
    const panel = document.querySelector('[data-panel="' + name + '"]');
    if (panel) setOpen(panel, true, { persist: false, focus: false });
  };

  /**
   * 供页面脚本调用：收起某个面板，并记住这个选择。
   *
   * @param {string} name - data-panel 的值。
   */
  window.closePanel = function (name) {
    const panel = document.querySelector('[data-panel="' + name + '"]');
    if (panel) setOpen(panel, false);
  };

  function init() {
    document.querySelectorAll("[data-panel]").forEach((panel) => {
      const toggle = panel.querySelector(".panel-toggle");
      const open = preferred(panel) || hasProblemFlash();
      setOpen(panel, open, { persist: false, focus: false });

      if (toggle) {
        toggle.addEventListener("click", () => {
          setOpen(panel, panel.dataset.open !== "true");
        });
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
