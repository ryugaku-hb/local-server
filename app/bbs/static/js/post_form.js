// BBS 页面交互：记住署名、桌面端回车发布、超长正文折叠、发布后局部刷新。
//
// 发布走 fetch：成功只替换帖子区片段并清空输入，失败就在表单下方提示，
// 不整页跳转。没有 JS（或浏览器太旧）时表单仍是普通 POST + 重定向（PRG），
// 功能不丢，只是要刷一次整页。

const STATUS_HIDE_DELAY = 4000; // ms，成功提示自动消失的时间

document.addEventListener("DOMContentLoaded", function () {
  const form = document.querySelector("#post-form");
  const authorInput = document.querySelector("#author");

  if (form) {
    restoreAuthor(authorInput);
    form.addEventListener("submit", function (event) {
      saveAuthor(authorInput);
      submitByFetch(event, form, authorInput);
    });
    bindEnterToSubmit(form);
  }

  // 删除也走局部刷新：列表就地更新，页面不跳回顶部
  document.addEventListener("submit", function (event) {
    const form = event.target.closest(".post-delete-form");
    if (!form || !window.fetch) return;
    // 用户在 confirm 里点了取消
    if (event.defaultPrevented) return;

    event.preventDefault();
    deleteByFetch(form);
  });

  collapseLongPosts(document);
});

/**
 * 提交删除请求，成功只替换帖子区。
 *
 * @param {HTMLFormElement} form - 帖子删除表单。
 */
function deleteByFetch(form) {
  fetch(form.action, {
    method: "POST",
    headers: { "X-Requested-With": "fetch" },
    credentials: "same-origin",
  })
    .then(async function (response) {
      if (!response.ok) {
        const payload = await response.json().catch(function () {
          return {};
        });
        throw new Error(payload.error || "删除失败（" + response.status + "）");
      }
      return response.text();
    })
    .then(function (html) {
      replacePostArea(html);
      showStatus(document.getElementById("post-status"), "ok", "已删除，列表已更新");
      // 与文件页一致：右下角再弹一条，页面没动也能一眼看到结果
      if (window.showToast) window.showToast("success", "帖子已删除");
    })
    .catch(function (error) {
      // 整页刷新会吞掉提示并跳回顶部，改成原地报错 + 静默同步一次列表
      const text = error.message || "删除失败，请重试";
      showStatus(document.getElementById("post-status"), "error", text);
      if (window.showToast) window.showToast("danger", text);
      resyncPostArea();
    });
}

/**
 * 出错后重新拉一次当前页，只替换帖子区。
 *
 * 保持页码、滚动位置和刚弹出的提示，只让列表回到服务端的真实状态；
 * 拿不到新片段时才退回整页刷新。
 */
function resyncPostArea() {
  fetch(window.location.href, { credentials: "same-origin", cache: "no-store" })
    .then(function (response) {
      if (!response.ok) throw new Error("同步列表失败");
      return response.text();
    })
    .then(function (html) {
      const current = document.getElementById("post-area");
      const holder = document.createElement("div");
      holder.innerHTML = html;
      const fresh = holder.querySelector("#post-area");
      if (!current || !fresh) throw new Error("找不到帖子区");
      fresh.classList.add("anim-swap");
      current.replaceWith(fresh);
      collapseLongPosts(fresh);
    })
    .catch(function () {
      window.location.reload();
    });
}

/**
 * 用 fetch 提交，成功后只替换帖子区。
 *
 * @param {SubmitEvent} event - 表单提交事件。
 * @param {HTMLFormElement} formEl - 发帖表单。
 * @param {HTMLInputElement|null} authorInput - 署名输入框。
 */
function submitByFetch(event, formEl, authorInput) {
  // 环境不支持就直接走原生提交，别把功能拦死
  if (!window.fetch || !window.FormData) return;

  // 浏览器原生校验（required / maxlength）先过一遍，不通过不接管
  if (!formEl.reportValidity()) {
    event.preventDefault();
    return;
  }
  event.preventDefault();

  const submit = document.getElementById("post-submit");
  const submitLabel = submit ? submit.textContent : "";
  if (submit) {
    submit.disabled = true;
    submit.textContent = "发布中…";
    submit.classList.add("is-busy");
  }

  const restoreSubmit = function () {
    if (!submit) return;
    submit.disabled = false;
    submit.textContent = submitLabel;
    submit.classList.remove("is-busy");
  };

  fetch(formEl.action, {
    method: "POST",
    body: new FormData(formEl),
    // 约定头：服务端据此只回帖子区片段 / 错误 JSON，而不是整页
    headers: { "X-Requested-With": "fetch" },
    credentials: "same-origin",
  })
    .then(async function (response) {
      if (!response.ok) {
        const payload = await response.json().catch(function () {
          return {};
        });
        throw new Error(payload.error || "发布失败（" + response.status + "）");
      }
      return response.text();
    })
    .then(function (html) {
      // 新发的那条在最上面，给它一次底色高亮
      replacePostArea(html, { highlight: true });

      // 清空标题与正文；署名保留，下次还能直接用
      const author = authorInput ? authorInput.value : "";
      formEl.reset();
      if (authorInput) authorInput.value = author;

      // 不再把焦点放回标题框：面板紧跟着收起，聚焦隐藏字段会把页面拽回顶部
      showStatus(document.getElementById("compose-status"), "ok", "已发布，列表已更新");
      // 与删帖、上传一致：右下角再弹一条，页面没动也能确认结果
      if (window.showToast) window.showToast("success", "帖子发布成功");
      // 发完就收起：把新帖和整张列表露出来，不用手动再点一次
      if (window.closePanel) window.closePanel("compose");
    })
    .catch(function (error) {
      const text = error.message || "发布失败，请重试";
      // 面板可能是收起的，先把发帖区展开，否则红字藏在里面看不见
      if (window.openPanel) window.openPanel("compose");
      showStatus(document.getElementById("compose-status"), "error", text);
      // 校验类失败用黄色，和服务端的 warning 语义对齐
      if (window.showToast) window.showToast("warning", text);
    })
    .then(restoreSubmit);
}

/**
 * 用片段替换整块帖子区（连容器一起换，避免只换内层时叠出重复 id）。
 *
 * @param {string} html - 服务端返回的帖子区片段。
 */
function replacePostArea(html, options) {
  const current = document.getElementById("post-area");
  if (!current) {
    // 结构对不上（比如模板改过）就退回整页刷新，别让内容静默丢失
    window.location.reload();
    return;
  }

  const holder = document.createElement("div");
  holder.innerHTML = html.trim();
  const fresh = holder.firstElementChild;
  if (!fresh) {
    window.location.reload();
    return;
  }

  // 新片段淡入，避免整块内容瞬间换脸
  fresh.classList.add("anim-swap");
  current.replaceWith(fresh);

  if (options && options.highlight) {
    const first = fresh.querySelector(".post-item");
    if (first) first.classList.add("is-new-post");
  }

  collapseLongPosts(fresh);
}

/**
 * 在卡片底部显示成功/失败提示。
 *
 * @param {HTMLElement|null} status - 提示元素（发帖区一个、帖子区一个）。
 * @param {"ok"|"error"} kind - 提示类型。
 * @param {string} text - 提示文案。
 */
function showStatus(status, kind, text) {
  if (!status) return;

  status.hidden = false;
  status.className = "card-status is-" + kind;
  status.textContent = text;

  // 重排一次再挂动画类，连续提示时也能重新播放
  void status.offsetWidth;
  status.classList.add("anim-pop");

  window.clearTimeout(status._hideTimer);
  if (kind === "ok") {
    status._hideTimer = window.setTimeout(function () {
      status.hidden = true;
    }, STATUS_HIDE_DELAY);
  }
}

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
 *
 * @param {ParentNode} root - 搜索范围；局部刷新后只处理新插入的节点。
 */
function collapseLongPosts(root) {
  // 与样式里的 max-height: 16rem 保持一致；根字号会随 Pico 的响应式字号变化
  const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
  const LIMIT = rem * 16;
  root.querySelectorAll(".post-content").forEach(function (el) {
    // 处理过的跳过，避免重复插按钮
    if (el.dataset.foldInit) return;
    if (el.scrollHeight <= LIMIT) return;
    el.dataset.foldInit = "1";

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
