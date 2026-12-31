/**
 * 文件重命名：列表里的铅笔按钮打开一个共享浮层，填好新名字后普通表单提交。
 *
 * 不做局部刷新：改名后文件名变了，整页刷新一次比就地改一行更不容易让人
 * 对着旧名字继续操作。列表局部替换后不需要重新绑定，事件挂在 document 上。
 */
(() => {
  const dialog = document.getElementById("file-rename");
  if (!dialog) return;

  const form = document.getElementById("file-rename-form");
  const input = document.getElementById("file-rename-input");
  const next = document.getElementById("file-rename-next");
  const cancel = document.getElementById("file-rename-cancel");

  // 只选中扩展名之前的部分，改名字时不用手动删掉 ".pdf"
  function selectStem(value) {
    const dot = value.lastIndexOf(".");
    input.focus({ preventScroll: true });
    if (dot > 0) {
      input.setSelectionRange(0, dot);
    } else {
      input.select();
    }
  }

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-rename-name]");
    if (!trigger) return;

    const name = trigger.dataset.renameName || "";
    form.action = trigger.dataset.renameUrl || "";
    input.value = name;
    next.value = window.location.pathname + window.location.search;

    if (!dialog.open) dialog.showModal();
    selectStem(name);
  });

  cancel.addEventListener("click", () => dialog.close());

  // 点遮罩关闭：dialog 自身之外的区域点上去 target 就是 dialog
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
})();
