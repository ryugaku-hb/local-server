// 记住每个页面各自的滚动位置：切走时存，回来时恢复。
// 点顶部导航来回切「文件管理 / 留言板」时，不再每次弹回顶部。

(() => {
  if (!window.sessionStorage) return;

  // 浏览器自带的历史位置恢复会和这里抢，统一交给自己管
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";

  // 带上查询串：?page=2 与第一页各记各的位置
  const storageKey = () => "scroll:" + location.pathname + location.search;

  function saveScroll() {
    try {
      sessionStorage.setItem(storageKey(), String(Math.round(window.scrollY)));
    } catch (error) {
      // 隐私模式等场景下可能写不进去，忽略即可
    }
  }

  function restoreScroll() {
    let saved = 0;
    try {
      saved = Number(sessionStorage.getItem(storageKey()) || 0);
    } catch (error) {
      return;
    }
    if (saved > 0) window.scrollTo(0, saved);
  }

  // 站内跳转：点击链接的瞬间先存一次（pagehide 不一定来得及）
  document.addEventListener(
    "click",
    (event) => {
      const link = event.target.closest("a");
      if (!link || link.target || link.hasAttribute("download")) return;
      if (link.origin !== location.origin) return;
      saveScroll();
    },
    true,
  );

  window.addEventListener("pagehide", saveScroll);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") saveScroll();
  });

  // 顶栏离开页首后加一层薄阴影：只切 class，过渡交给 CSS
  // 滚动事件本身就按帧触发，这里不再套 rAF，省掉一层调度
  const nav = document.querySelector(".app-nav");
  if (nav) {
    const syncNav = () => nav.classList.toggle("is-scrolled", window.scrollY > 4);
    window.addEventListener("scroll", syncNav, { passive: true });
    syncNav();
  }

  // 本脚本在 body 末尾，布局已就绪先恢复一次；load 后再兜一次（页面高度可能刚稳定）
  restoreScroll();
  window.addEventListener(
    "load",
    () => {
      if (window.scrollY === 0) restoreScroll();
    },
    { once: true },
  );
})();
