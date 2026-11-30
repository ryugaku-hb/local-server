// 文件列表：删除改成局部刷新，页面不跳回顶部。
//
// 表单自带 confirm，取消时事件已被 preventDefault，这里直接跳过；
// 没有 JS 时表单仍是普通 POST + 重定向，功能不丢。

(() => {
  const STATUS_HIDE_DELAY = 3000; // ms，成功提示自动消失的时间

  document.addEventListener("change", function (event) {
    const target = event.target;
    if (target.id === "file-select-all") {
      document.querySelectorAll(".file-select").forEach(function (box) {
        box.checked = target.checked;
      });
      syncBatchSelection();
      return;
    }
    if (target.classList.contains("file-select")) syncBatchSelection();
  });

  document.addEventListener("file-area:updated", syncBatchSelection);

  document.addEventListener("submit", function (event) {
    const batchForm = event.target.closest(".file-batch-form");
    if (batchForm && window.fetch) {
      // 用户在确认框里点了取消
      if (event.defaultPrevented) return;
      // 「打包下载」用 formmethod=get，交给浏览器直接下载，不要转成批量删除
      if (event.submitter && event.submitter.dataset.batchAction === "download") return;
      event.preventDefault();
      batchDeleteByFetch(batchForm);
      return;
    }

    const form = event.target.closest(".file-delete-form");
    if (!form || !window.fetch) return;
    // 用户在 confirm 里点了取消
    if (event.defaultPrevented) return;

    event.preventDefault();
    deleteByFetch(form);
  });

  /**
   * 同步批量操作栏：已选数量、全选框的半选状态、按钮可用性。
   */
  function syncBatchSelection() {
    const boxes = Array.from(document.querySelectorAll(".file-select"));
    const checked = boxes.filter(function (box) {
      return box.checked;
    });
    const counter = document.getElementById("file-selected-count");
    const selectAll = document.getElementById("file-select-all");

    if (counter) counter.textContent = "已选 " + checked.length + " 个";

    document.querySelectorAll("[data-batch-action]").forEach(function (button) {
      button.disabled = checked.length === 0;
    });

    if (selectAll) {
      selectAll.disabled = boxes.length === 0;
      selectAll.checked = boxes.length > 0 && checked.length === boxes.length;
      selectAll.indeterminate = checked.length > 0 && checked.length < boxes.length;
    }
  }

  /**
   * 批量删除选中的文件，成功只替换文件区。
   *
   * @param {HTMLFormElement} form - 批量表单。
   */
  function batchDeleteByFetch(form) {
    const data = new FormData(form);
    const count = data.getAll("files").length;
    if (!count) return;

    fetch(form.action, {
      method: "POST",
      body: data,
      headers: { "X-Requested-With": "fetch" },
      credentials: "same-origin",
    })
      .then(async function (response) {
        const payload = await response.json().catch(function () {
          return {};
        });
        if (!response.ok) {
          throw new Error(payload.error || payload.message || "批量删除失败（" + response.status + "）");
        }
        return payload;
      })
      .then(function (payload) {
        if (payload.files_html) replaceFileArea(payload.files_html);
        const text = payload.message || "批量删除完成";
        showStatus(payload.category === "danger" ? "error" : "ok", text);
        if (window.showToast) window.showToast(payload.category || "success", text);
      })
      .catch(function (error) {
        console.warn(error);
        const text = error.message || "批量删除失败，请重试";
        showStatus("error", text);
        if (window.showToast) window.showToast("danger", text);
        resyncArea("file-area");
      });
  }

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
      body: new FormData(form),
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
        document.dispatchEvent(new CustomEvent("file-area:updated"));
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
    document.dispatchEvent(new CustomEvent("file-area:updated"));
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

  syncBatchSelection();
})();
