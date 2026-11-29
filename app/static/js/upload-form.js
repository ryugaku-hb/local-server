/**
 * 上传框交互：点击/拖放添加文件、格式预检、逐个移除、总量超限预检。
 *
 * 原生 <input type="file"> 视觉隐藏，但仍是真正的提交载体：
 * 每次增删都重建一个 DataTransfer 再赋回 input.files，
 * 这样表单提交的内容和页面上列出的清单永远一致。
 */
(() => {
  const form = document.getElementById("upload-form");
  if (!form) return;

  const input = document.getElementById("fileInput");
  const dropzone = document.getElementById("dropzone");
  const list = document.getElementById("selected-list");
  const hint = document.getElementById("upload-hint");
  const title = document.getElementById("dropzone-title");
  const submit = document.getElementById("upload-submit");
  const warn = document.getElementById("format-warn");
  const progress = document.getElementById("upload-progress");
  const progressBar = document.getElementById("upload-progress-bar");
  const progressText = document.getElementById("upload-progress-text");
  const progressTrack = progress ? progress.querySelector(".upload-progress-track") : null;
  const maxBytes = Number(form.dataset.maxBytes || 0);
  // 与后端 ALLOWED_EXTENSIONS 同源，由模板写进 data-allowed
  const allowed = new Set((form.dataset.allowed || "").split(",").filter(Boolean));
  const baseHint = hint.textContent.trim();
  const baseTitle = title.textContent;

  /** 当前待上传的文件（数组形式，便于按索引删除与去重） */
  const picked = [];

  /** 取小写扩展名；没有扩展名返回空串（与后端 allowed_file 判定一致） */
  function extensionOf(name) {
    const dot = name.lastIndexOf(".");
    return dot < 0 ? "" : name.slice(dot + 1).toLowerCase();
  }

  /** 与后端 human_size 对齐的容量格式：1024 进制、6 位有效数字 */
  function formatSize(bytes) {
    let size = bytes;
    for (const unit of ["B", "KB", "MB", "GB", "TB"]) {
      if (size < 1024 || unit === "TB") {
        const value = unit === "B" ? String(Math.round(size)) : String(Number(size.toPrecision(6)));
        return `${value} ${unit}`;
      }
      size /= 1024;
    }
  }

  const totalBytes = () => picked.reduce((sum, file) => sum + file.size, 0);

  /** 把文件加入待传清单，返回被拒的文件名（格式不在白名单或重复） */
  function addFiles(fileList) {
    const rejected = [];
    for (const file of Array.from(fileList)) {
      if (!allowed.has(extensionOf(file.name))) {
        rejected.push(file.name);
        continue;
      }
      // 同名同大小同修改时间视为同一个文件，避免重复堆叠
      const exists = picked.some(
        (item) => item.name === file.name && item.size === file.size && item.lastModified === file.lastModified,
      );
      if (!exists) picked.push(file);
    }
    return rejected;
  }

  /** 展示被拒文件：明确说清「没加进来」而不是静默吞掉 */
  function showRejected(rejected) {
    warn.hidden = rejected.length === 0;
    warn.textContent =
      rejected.length > 0
        ? `已忽略 ${rejected.length} 个不支持的文件：${rejected.join("、")}`
        : "";
  }

  /** 把 picked 数组同步回原生 input，提交时才带上这些文件 */
  function syncInput() {
    const transfer = new DataTransfer();
    for (const file of picked) transfer.items.add(file);
    input.files = transfer.files;
  }

  /**
   * 重绘已选清单。
   *
   * @param {number} enterFrom - 本次新增的起始下标；只有它之后的条目播入场动画，
   *   已存在的条目重渲染时不跟着闪一下。
   */
  function render(enterFrom = -1) {
    list.replaceChildren();
    list.hidden = picked.length === 0;
    dropzone.classList.toggle("is-compact", picked.length > 0);

    for (const [index, file] of picked.entries()) {
      const item = document.createElement("li");
      item.className = "selected-item";
      if (enterFrom >= 0 && index >= enterFrom) {
        item.classList.add("is-new");
        // 同批加入的文件依次进场，最多错开 6 条
        item.style.animationDelay = `${Math.min(index - enterFrom, 6) * 35}ms`;
      }

      const name = document.createElement("span");
      name.className = "selected-name";
      name.textContent = file.name;
      name.title = file.name;

      const size = document.createElement("span");
      size.className = "selected-size";
      size.textContent = formatSize(file.size);

      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "selected-remove";
      remove.dataset.index = String(index);
      remove.textContent = "×";
      remove.setAttribute("aria-label", `移除 ${file.name}`);

      item.append(name, size, remove);
      list.append(item);
    }

    // 有文件时提示切到「已选 N 个 · 共 X」，超限转红并禁用提交
    const over = maxBytes > 0 && totalBytes() > maxBytes;
    if (picked.length === 0) {
      hint.classList.remove("is-over");
      hint.textContent = baseHint;
      title.textContent = baseTitle;
    } else {
      hint.classList.toggle("is-over", over);
      hint.textContent = over
        ? `共 ${picked.length} 个文件 · ${formatSize(totalBytes())}，超出单次上限`
        : `已选 ${picked.length} 个文件 · 共 ${formatSize(totalBytes())}`;
      title.textContent = "继续添加文件";
    }
    submit.disabled = picked.length === 0 || over;
  }

  input.addEventListener("change", () => {
    const before = picked.length;
    showRejected(addFiles(input.files));
    syncInput();
    render(before);
  });

  list.addEventListener("click", (event) => {
    const remove = event.target.closest(".selected-remove");
    if (!remove) return;

    const item = remove.closest(".selected-item");
    // 正在收起的条目不再响应，避免连点把下标弄乱
    if (!item || item.classList.contains("is-leaving")) return;

    const file = picked[Number(remove.dataset.index)];
    item.classList.add("is-leaving");

    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      // 按对象引用回查下标：即使期间删了别的条目也不会错位
      const at = picked.indexOf(file);
      if (at >= 0) picked.splice(at, 1);
      syncInput();
      render();
    };

    // 动画结束后出列；动画被系统禁用时由定时器兜底
    item.addEventListener("animationend", finish, { once: true });
    window.setTimeout(finish, 260);
  });

  // 拖放：dragover 必须 preventDefault，否则不会触发 drop
  dropzone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropzone.classList.add("is-dragover");
  });

  dropzone.addEventListener("dragleave", (event) => {
    if (dropzone.contains(event.relatedTarget)) return;
    dropzone.classList.remove("is-dragover");
  });

  dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropzone.classList.remove("is-dragover");
    if (event.dataTransfer.files.length === 0) return;
    const before = picked.length;
    showRejected(addFiles(event.dataTransfer.files));
    syncInput();
    render(before);
  });

  // 拖到页面其它位置时不要让浏览器直接打开文件
  for (const type of ["dragover", "drop"]) {
    document.addEventListener(type, (event) => {
      if (!dropzone.contains(event.target)) event.preventDefault();
    });
  }

  /** 更新进度条与百分比；0~1 之外的输入会被夹住 */
  function setProgress(ratio) {
    if (!progress) return;
    const percent = Math.round(Math.max(0, Math.min(1, ratio)) * 100);
    progress.hidden = false;
    progressBar.style.width = `${percent}%`;
    progressText.textContent = `${percent}%`;
    if (progressTrack) progressTrack.setAttribute("aria-valuenow", String(percent));
  }

  /** 把提交按钮恢复成可再次点击的常态 */
  function resetSubmit() {
    submit.textContent = "上传";
    submit.classList.remove("is-busy");
    submit.disabled = picked.length === 0;
  }

  /** 用返回的文件区片段就地替换列表，保留页面位置 */
  function replaceFileArea(html) {
    const holder = document.createElement("div");
    holder.innerHTML = html;
    const fresh = holder.querySelector("#file-area");
    const current = document.getElementById("file-area");
    if (!fresh || !current) {
      window.location.reload();
      return;
    }
    fresh.classList.add("anim-swap");
    current.replaceWith(fresh);
  }

  /** 失败时原地提示：保留已选清单，用户可以直接重试 */
  function failUpload(message) {
    if (progress) {
      progress.hidden = false;
      progress.classList.add("is-error");
      progressText.textContent = "失败";
    }
    if (window.showToast) window.showToast("danger", message);
  }

  /**
   * 用 XHR 提交，才能拿到上传进度。
   *
   * 服务端在收到 X-Requested-With: fetch 时回 JSON（文案 + 文件区片段），
   * 这里就地替换列表并弹浮层，不整页刷新，也不打断滚动位置。
   */
  function uploadWithProgress() {
    const xhr = new XMLHttpRequest();
    const data = new FormData(form);

    xhr.open("POST", form.action, true);
    xhr.setRequestHeader("X-Requested-With", "fetch");

    submit.disabled = true;
    submit.textContent = "上传中…";
    submit.classList.add("is-busy");
    if (progress) {
      progress.classList.remove("is-error", "is-done");
      setProgress(0);
    }

    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) setProgress(event.loaded / event.total);
    });

    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        let payload = {};
        try {
          payload = JSON.parse(xhr.responseText);
        } catch (error) {
          console.warn(error);
          failUpload("上传已完成，但服务器返回无法识别");
          resetSubmit();
          return;
        }

        setProgress(1);
        if (progress) progress.classList.add("is-done");
        if (payload.files_html) replaceFileArea(payload.files_html);
        if (window.showToast) {
          window.showToast(payload.category || "success", payload.message || "上传完成");
        }

        // 清空已选清单，面板保持展开，方便继续传下一批
        picked.length = 0;
        syncInput();
        render();
        resetSubmit();

        window.setTimeout(() => {
          if (!progress) return;
          progress.hidden = true;
          progress.classList.remove("is-done");
          progressBar.style.width = "0";
          progressText.textContent = "0%";
        }, 600);
        return;
      }

      const tooLarge = xhr.status === 413;
      const limit = maxBytes ? formatSize(maxBytes) : "";
      failUpload(
        tooLarge
          ? `超过单次上传上限${limit ? "（" + limit + "）" : ""}，请分批上传`
          : `上传失败（HTTP ${xhr.status}），请重试`,
      );
      resetSubmit();
    });

    xhr.addEventListener("error", () => {
      failUpload("网络中断，文件没有传完，请重试");
      resetSubmit();
    });

    xhr.send(data);
  }

  form.addEventListener("submit", (event) => {
    if (picked.length === 0) {
      event.preventDefault();
      return;
    }
    // 有 XHR 时接管提交；没有 XHR 的老浏览器仍走原生表单
    if (!window.XMLHttpRequest || !window.FormData) return;
    event.preventDefault();
    uploadWithProgress();
  });

  // 初始态：没有文件时按钮不可用
  submit.disabled = true;
})();
