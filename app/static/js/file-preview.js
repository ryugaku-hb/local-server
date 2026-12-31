/**
 * 文件预览：点列表里的文件图标，用原生 dialog 全屏查看图片 / 视频 / PDF。
 *
 * 列表刷新（上传、删除）后不需要重新绑定：每次打开都从 #file-area 重新收集
 * 可预览的行，因此局部替换后的新图标按钮也能直接用。
 */
(() => {
  const dialog = document.getElementById("file-preview");
  if (!dialog) return;

  const media = document.getElementById("preview-media");
  const stage = document.getElementById("preview-stage");
  const title = document.getElementById("preview-title");
  const kindLabel = document.getElementById("preview-kind");
  const counter = document.getElementById("preview-counter");
  const hint = document.getElementById("preview-hint");
  const prevButton = document.getElementById("preview-prev");
  const nextButton = document.getElementById("preview-next");
  const closeButton = document.getElementById("preview-close");
  const downloadLink = document.getElementById("preview-download");
  const newTabLink = document.getElementById("preview-newtab");

  const KIND_LABELS = { image: "图片", video: "视频", pdf: "PDF", text: "文本" };
  // 高宽比超过这个值的图片按「长图」处理：铺满可读宽度并允许纵向滚动
  const LONG_IMAGE_RATIO = 1.8;
  let items = [];
  let index = 0;
  let touchStart = null;
  let revealTimer = 0;

  const thumbs = () =>
    Array.from(document.querySelectorAll("#file-area .file-preview-trigger"));

  function show(start, nodes) {
    items = nodes.map((node) => ({ ...node.dataset }));
    if (!items.length) return;

    index = Math.max(0, Math.min(start, items.length - 1));
    if (!dialog.open) {
      dialog.showModal();
      closeButton.focus({ preventScroll: true });
    }
    render();
  }

  function cleanup() {
    clearTimeout(revealTimer);
    media.classList.remove("is-long-image");
    media.scrollTop = 0;
    media.querySelectorAll("video").forEach((video) => {
      video.pause();
      video.removeAttribute("src");
      video.load();
    });
    media.replaceChildren();
  }

  function finishLoading(element, spinner) {
    clearTimeout(revealTimer);
    spinner.remove();
    element.classList.add("is-ready");
  }

  // 某些浏览器（或 PDF 插件被禁用时）不会触发 load，兜底也要把内容露出来
  function revealLater(element, spinner, delay) {
    clearTimeout(revealTimer);
    revealTimer = setTimeout(() => finishLoading(element, spinner), delay);
  }

  function showError(message, item) {
    const box = document.createElement("div");
    box.className = "preview-error";

    const text = document.createElement("p");
    text.textContent = message;

    const link = document.createElement("a");
    link.href = item.downloadUrl || item.previewUrl;
    link.textContent = "下载后查看";

    box.append(text, link);
    media.replaceChildren(box);
  }

  function buildMedia(item) {
    const spinner = document.createElement("div");
    spinner.className = "preview-spinner";
    spinner.setAttribute("aria-hidden", "true");
    media.replaceChildren(spinner);
    media.classList.remove("is-long-image");
    media.scrollTop = 0;

    if (item.previewKind === "image") {
      const image = new Image();
      image.className = "preview-media-el";
      image.alt = item.previewName || "";
      image.onload = () => {
        // 切到下一张后旧图可能才加载完，别把长图样式误加到新图上
        if (!image.isConnected) return;
        if (image.naturalHeight > image.naturalWidth * LONG_IMAGE_RATIO) {
          media.classList.add("is-long-image");
          if (hint) {
            hint.textContent = items.length > 1
              ? "长图可上下滚动 · ← → 切换 · Esc 关闭"
              : "长图可上下滚动 · Esc 关闭";
          }
        }
        finishLoading(image, spinner);
      };
      image.onerror = () => {
        if (image.isConnected) showError("图片加载失败。", item);
      };
      media.append(image);
      image.src = item.previewUrl;
      revealLater(image, spinner, 6000);
      return;
    }

    if (item.previewKind === "video") {
      const video = document.createElement("video");
      video.className = "preview-media-el";
      video.controls = true;
      video.playsInline = true;
      video.preload = "metadata";
      video.src = item.previewUrl;
      video.addEventListener(
        "loadedmetadata",
        () => finishLoading(video, spinner),
        { once: true },
      );
      video.addEventListener(
        "error",
        () => showError("浏览器无法播放这个视频，可能是编码不支持。", item),
        { once: true },
      );
      media.append(video);
      // 只是让控件尽快出现；真正的播放仍由用户点播放键发起
      revealLater(video, spinner, 4000);
      return;
    }

    const frame = document.createElement("iframe");
    // 文本用白底 iframe：浏览器会按纯文本渲染，不再执行任何标记
    const textMode = item.previewKind === "text";
    frame.className = textMode
      ? "preview-media-el preview-text"
      : "preview-media-el preview-pdf";
    frame.title = item.previewName || (textMode ? "文本预览" : "PDF 预览");
    frame.src = item.previewUrl;
    frame.addEventListener("load", () => finishLoading(frame, spinner), {
      once: true,
    });
    media.append(frame);
    // 内嵌 PDF 查看器不一定触发 load，超时后先把 iframe 露出来
    revealLater(frame, spinner, 3000);
  }

  function render() {
    const item = items[index];
    if (!item) return;

    cleanup();
    title.textContent = item.previewName || "未命名文件";
    title.title = item.previewName || "";
    kindLabel.textContent = KIND_LABELS[item.previewKind] || "预览";
    kindLabel.dataset.kind = item.previewKind || "";
    counter.textContent = `${index + 1} / ${items.length}`;
    const multiple = items.length > 1;
    if (hint) {
      hint.dataset.kind = item.previewKind || "";
      if (item.previewKind === "pdf") {
        hint.textContent = "PDF 没显示？点右上角「新窗口」";
      } else {
        hint.textContent = multiple ? "← → 切换 · Esc 关闭" : "Esc 关闭";
      }
    }

    downloadLink.href = item.downloadUrl || "#";
    newTabLink.href = item.previewUrl || "#";

    prevButton.disabled = !multiple;
    nextButton.disabled = !multiple;
    prevButton.hidden = !multiple;
    nextButton.hidden = !multiple;

    buildMedia(item);
  }

  function step(delta) {
    if (items.length < 2) return;
    index = (index + delta + items.length) % items.length;
    render();
  }

  document.addEventListener("click", (event) => {
    const thumb = event.target.closest(".file-preview-trigger");
    if (!thumb) return;

    const nodes = thumbs();
    show(nodes.indexOf(thumb), nodes);
  });

  closeButton.addEventListener("click", () => dialog.close());
  prevButton.addEventListener("click", () => step(-1));
  nextButton.addEventListener("click", () => step(1));

  dialog.addEventListener("keydown", (event) => {
    // 视频聚焦时左右键应该拖进度，不要被当成换文件
    if (event.target.closest && event.target.closest("video")) return;

    if (event.key === "ArrowLeft") {
      event.preventDefault();
      step(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      step(1);
    }
  });

  // 点遮罩关闭：dialog 本身铺满屏幕，shell 之外的部分点上去 target 就是 dialog
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });

  dialog.addEventListener("close", () => {
    cleanup();
    items = [];
  });

  // 手机左右滑：只对图片生效，避免和视频进度条、PDF 滚动打架
  stage.addEventListener(
    "touchstart",
    (event) => {
      if (event.touches.length !== 1) return;
      touchStart = {
        x: event.touches[0].clientX,
        y: event.touches[0].clientY,
      };
    },
    { passive: true },
  );

  stage.addEventListener(
    "touchend",
    (event) => {
      if (!touchStart || !items[index] || items[index].previewKind !== "image") {
        touchStart = null;
        return;
      }
      const touch = event.changedTouches[0];
      const dx = touch.clientX - touchStart.x;
      const dy = touch.clientY - touchStart.y;
      touchStart = null;

      if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.4) {
        step(dx < 0 ? 1 : -1);
      }
    },
    { passive: true },
  );
})();
