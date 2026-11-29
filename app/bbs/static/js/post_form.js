// BBS 页面的轻量交互：记住署名、桌面端回车发布、超长正文折叠
// 提交走普通表单 POST + 重定向（PRG），不拦截 submit，出错由服务端 flash 提示

document.addEventListener("DOMContentLoaded", function () {
  const form = document.querySelector("#post-form");
  const authorInput = document.querySelector("#author");

  if (form) {
    restoreAuthor(authorInput);
    form.addEventListener("submit", function () {
      saveAuthor(authorInput);
    });
    bindEnterToSubmit(form);
  }

  collapseLongPosts();
});

/**
 * 在正文框里按 Enter 直接发布；Shift + Enter 仍是换行。
 * 只在精确指针（鼠标/触控板）设备上启用，手机端保留回车的默认换行行为。
 *
 * @param {HTMLFormElement} formEl - 发帖表单。
 */
function bindEnterToSubmit(formEl) {
  const textarea = formEl.querySelector("#content");
  if (!textarea || !window.matchMedia("(pointer: fine)").matches) return;

  textarea.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" || e.shiftKey) return;
    e.preventDefault();
    // requestSubmit 会走浏览器原生校验（required / maxlength）
    formEl.requestSubmit();
  });
}

/**
 * 正文超过折叠高度时加渐隐并补一个「展开全文」按钮。
 * 阈值与样式里的 max-height: 16rem 保持一致。
 */
function collapseLongPosts() {
  const LIMIT = 256; // px，约等于 16rem
  document.querySelectorAll(".post-content").forEach(function (el) {
    if (el.scrollHeight <= LIMIT) return;

    el.classList.add("is-collapsed");

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "post-expand";
    toggle.textContent = "展开全文";
    toggle.addEventListener("click", function () {
      const collapsed = el.classList.toggle("is-collapsed");
      toggle.textContent = collapsed ? "展开全文" : "收起";
    });

    el.after(toggle);
  });
}

/**
 * 从 localStorage 中恢复署名，填充到输入框。
 *
 * @param {HTMLInputElement|null} inputEl - 署名输入框，缺失时不做任何事。
 */
function restoreAuthor(inputEl) {
  if (!inputEl) return;
  const saved = localStorage.getItem("bbs_author");
  if (saved) inputEl.value = saved;
}

/**
 * 把当前署名存进 localStorage，方便下次直接发布。
 *
 * @param {HTMLInputElement|null} inputEl - 署名输入框，缺失时不做任何事。
 */
function saveAuthor(inputEl) {
  if (!inputEl) return;
  const value = inputEl.value.trim();
  if (value) {
    localStorage.setItem("bbs_author", value);
  } else {
    localStorage.removeItem("bbs_author");
  }
}
