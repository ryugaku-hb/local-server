// 文件列表：删除改成局部刷新，页面不跳回顶部。
//
// 表单自带 confirm，取消时事件已被 preventDefault，这里直接跳过；
// 没有 JS 时表单仍是普通 POST + 重定向，功能不丢。

(() => {
  const STATUS_HIDE_DELAY = 3000; // ms，成功提示自动消失的时间

  document.addEventListener("submit", function (event) {
    const form = event.target.closest(".file-delete-form");
    if (!form || !window.fetch) return;
    // 用户在 confirm 里点了取消
    if (event.defaultPrevented) return;

    event.preventDefault();
    deleteByFetch(form);
  });

  /**
   * 提交删除请求，成功只替换文件区。
   *
   * @param {HTMLFormElement} form - 删除表单。
   */
  function deleteByFetch(form) {
    const link = form.closest("tr") && form.closest("tr").querySelector(".file-name");
    const filename = link ? link.textContent.trim() : "文件";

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
        replaceFileArea(html);
        showStatus("ok", "已删除 " + filename);
        // 同时弹一条和上传结果同款的右下角提示：页面不动，也能一眼看到结果
        if (window.showToast) window.showToast("success", "已删除 " + filename);
      })
      .catch(function (error) {
        // 失败少见（文件已被别人删掉、目录被改了权限之类）。整页刷新会把刚弹出的
        // 提示冲掉、也会跳回顶部，所以先原地说明原因，再静默核对一次真实列表。
        console.warn(error);
        const text = error.message || "删除失败，请重试";
        showStatus("error", text);
        if (window.showToast) window.showToast("danger", text);
        resyncArea("file-area");
      });
  }

  /**
   * 出错后重新拉一次当前页，只把文件区换掉。
   *
   * 列表回到服务端的真实状态，同时保留页面位置与刚弹出的提示；
   * 拿不到新片段时才退回整页刷新，避免内容停留在旧状态。
   *
   * @param {string} areaId - 要替换的区域 id。
   */
  function resyncArea(areaId) {
    fetch(window.location.href, { credentials: "same-origin", cache: "no-store" })
      .then(function (response) {
        if (!response.ok) throw new Error("同步列表失败");
        return response.text();
      })
      .then(function (html) {
        const current = document.getElementById(areaId);
        const holder = document.createElement("div");
        holder.innerHTML = html;
        const fresh = holder.querySelector("#" + areaId);
        if (!current || !fresh) throw new Error("找不到文件区");
        fresh.classList.add("anim-swap");
        current.replaceWith(fresh);
      })
      .catch(function () {
        window.location.reload();
      });
  }

  /**
   * 用片段替换文件区（连容器一起换，避免重复 id）。
   * 不做 scrollTo：浏览器自带的滚动锚定会保持当前可视位置。
   *
   * @param {string} html - 服务端返回的文件区片段。
   */
  function replaceFileArea(html) {
    const current = document.getElementById("file-area");
    if (!current) {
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

    // 新片段淡入并轻微上移，替代「内容瞬间换掉」的突兀感
    fresh.classList.add("anim-swap");
    current.replaceWith(fresh);
  }

  /**
   * 在文件卡片底部显示结果提示。
   *
   * @param {"ok"|"error"} kind - 提示类型。
   * @param {string} text - 提示文案。
   */
  function showStatus(kind, text) {
    const status = document.getElementById("file-status");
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
})();
