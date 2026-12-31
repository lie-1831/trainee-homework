/* 待办清单前端逻辑：原生 JS，无框架，全部数据通过 /todos 接口读写 */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const form = $("add-form");
  const titleInput = $("title");
  const searchInput = $("search");
  const listEl = $("list");
  const emptyEl = $("empty");
  const statsEl = $("stats");
  const filtersEl = $("filters");
  const toastEl = $("toast");

  const state = {
    items: [],        // 当前搜索结果（或全量）
    filter: "all",    // all | open | done
    keyword: "",      // 当前搜索关键词
    loading: false,
  };

  let toastTimer = null;
  function toast(message) {
    toastEl.textContent = message;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastEl.hidden = true; }, 2600);
  }

  /* ---------- 接口封装 ---------- */
  async function api(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const resp = await fetch(path, opts);
    if (resp.status === 204) return { ok: true, status: 204, data: null };

    let data = null;
    try { data = await resp.json(); } catch (_) { /* 空响应体 */ }
    return { ok: resp.ok, status: resp.status, data };
  }

  /* 拉取列表；带关键词无匹配时服务端返回 404 no_match，按“空列表”处理 */
  async function load() {
    state.loading = true;
    const q = state.keyword.trim();
    const path = q ? "/todos?q=" + encodeURIComponent(q) : "/todos";
    try {
      const res = await api("GET", path);
      if (res.ok) {
        state.items = res.data.items || [];
      } else if (res.status === 404 && res.data && res.data.code === "no_match") {
        state.items = [];
      } else {
        toast((res.data && res.data.error) || "加载失败，请检查服务是否启动");
        state.items = [];
      }
    } catch (err) {
      toast("连不上服务：" + err.message);
      state.items = [];
    } finally {
      state.loading = false;
      render();
    }
  }

  /* ---------- 渲染 ---------- */
  function visibleItems() {
    if (state.filter === "open") return state.items.filter((t) => !t.done);
    if (state.filter === "done") return state.items.filter((t) => t.done);
    return state.items;
  }

  function render() {
    const items = visibleItems();
    listEl.textContent = "";

    for (const todo of items) {
      listEl.appendChild(renderItem(todo));
    }

    const total = state.items.length;
    const doneCount = state.items.filter((t) => t.done).length;
    if (state.keyword.trim()) {
      statsEl.textContent = `搜索「${state.keyword.trim()}」：${total} 条，已完成 ${doneCount}`;
    } else {
      statsEl.textContent = total ? `共 ${total} 条，已完成 ${doneCount}` : "";
    }

    if (items.length === 0) {
      emptyEl.hidden = false;
      if (state.keyword.trim()) {
        emptyEl.textContent = `没有匹配「${state.keyword.trim()}」的待办`;
      } else if (state.filter === "done") {
        emptyEl.textContent = "还没有已完成的待办";
      } else if (state.filter === "open") {
        emptyEl.textContent = "没有未完成的待办，干得漂亮";
      } else {
        emptyEl.textContent = "还没有待办，在上面输入一条开始吧";
      }
    } else {
      emptyEl.hidden = true;
    }
  }

  function renderItem(todo) {
    const li = document.createElement("li");
    li.className = "item" + (todo.done ? " done" : "");
    li.dataset.id = todo.id;

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = todo.done;
    checkbox.setAttribute("aria-label", "标记完成");
    checkbox.addEventListener("change", () => toggleDone(todo, checkbox.checked));

    const text = document.createElement("span");
    text.className = "text";
    text.textContent = todo.title;

    const acts = document.createElement("div");
    acts.className = "acts";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.textContent = "编辑";
    editBtn.addEventListener("click", () => startEdit(li, todo));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "del";
    delBtn.textContent = "删除";
    delBtn.addEventListener("click", () => removeTodo(todo));

    acts.appendChild(editBtn);
    acts.appendChild(delBtn);
    li.appendChild(checkbox);
    li.appendChild(text);
    li.appendChild(acts);
    return li;
  }

  /* ---------- 操作 ---------- */
  async function addTodo(title) {
    const res = await api("POST", "/todos", { title });
    if (!res.ok) {
      toast((res.data && res.data.error) || "添加失败");
      return false;
    }
    return true;
  }

  async function toggleDone(todo, done) {
    const res = await api("PATCH", "/todos/" + todo.id, { done });
    if (!res.ok) {
      toast((res.data && res.data.error) || "更新失败");
    }
    await load();
  }

  async function removeTodo(todo) {
    const res = await api("DELETE", "/todos/" + todo.id);
    if (!res.ok && res.status !== 404) {
      toast((res.data && res.data.error) || "删除失败");
    }
    await load();
  }

  async function renameTodo(todo, title) {
    const res = await api("PATCH", "/todos/" + todo.id, { title });
    if (!res.ok) {
      toast((res.data && res.data.error) || "保存失败");
    }
    await load();
  }

  /* 行内编辑：把文本换成输入框，Enter 保存 / Esc 取消 */
  function startEdit(li, todo) {
    if (li.classList.contains("editing")) return;
    li.classList.add("editing");

    const text = li.querySelector(".text");
    const acts = li.querySelector(".acts");

    const input = document.createElement("input");
    input.type = "text";
    input.className = "edit-input";
    input.maxLength = 200;
    input.value = todo.title;

    const saveBtn = document.createElement("button");
    saveBtn.type = "button";
    saveBtn.className = "save";
    saveBtn.textContent = "保存";

    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "cancel";
    cancelBtn.textContent = "取消";

    const finish = (commit) => {
      const next = input.value.trim();
      input.remove();
      saveBtn.remove();
      cancelBtn.remove();
      text.hidden = false;
      acts.hidden = false;
      li.classList.remove("editing");
      if (!commit) return;
      if (!next) { toast("标题不能为空"); return; }
      if (next === todo.title) return;
      renameTodo(todo, next);
    };

    saveBtn.addEventListener("click", () => finish(true));
    cancelBtn.addEventListener("click", () => finish(false));
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") finish(true);
      else if (e.key === "Escape") finish(false);
    });

    text.hidden = true;
    acts.hidden = true;
    li.insertBefore(input, acts);
    li.insertBefore(saveBtn, acts);
    li.insertBefore(cancelBtn, acts);
    input.focus();
    input.select();
  }

  /* ---------- 事件绑定 ---------- */
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = titleInput.value.trim();
    if (!title) { titleInput.focus(); return; }
    titleInput.disabled = true;
    const ok = await addTodo(title);
    titleInput.disabled = false;
    if (ok) {
      titleInput.value = "";
      titleInput.focus();
      await load();
    }
  });

  filtersEl.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-filter]");
    if (!btn) return;
    state.filter = btn.dataset.filter;
    for (const b of filtersEl.querySelectorAll("button")) {
      b.classList.toggle("active", b === btn);
    }
    render();
  });

  let searchTimer = null;
  searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.keyword = searchInput.value;
      load();
    }, 250);
  });

  /* 首次加载 */
  load();
})();
