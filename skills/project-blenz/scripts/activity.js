window.activityView = function activityView(body) {
  const board = el("section", "board scroll activity");
  const style = el("style", null, `
    .activity .entry { display:grid; grid-template-columns:minmax(120px,1fr) minmax(0,3fr) auto;
      gap:12px 22px; align-items:center; padding:16px 0; border-bottom:1px solid var(--rule); overflow-wrap:anywhere; }
    .activity .entry small { display:block; color:var(--mist); margin-top:3px; font-size:14px; }
    .activity .entry a { color:var(--marigold); padding:10px 0; font-weight:700; }
    .activity h2 { margin:24px 0 0; }
    .activity .waiting { color:var(--marigold); }
    .activity .running { color:var(--mint); }
    @media(max-width:600px) {
      .activity .entry { grid-template-columns:1fr auto; gap:6px 10px; }
      .activity .task { grid-row:2; grid-column:1/-1; }
    }`);
  const note = el("p", "empty", "Last reported tasks and pitch decisions. Times show the latest update from each agent.");
  const notice = el("p", "empty", "Loading activity…"), list = el("div");
  notice.setAttribute("role", "status");
  board.append(style, note, notice, list);
  body.append(board);
  let previous, pending = false;
  every(5000, async () => {
    if (pending) return;
    pending = true;
    try {
      const rows = await api("/api/activity");
      notice.hidden = rows.length > 0;
      if (!rows.length) notice.textContent = "No activity yet. Submit a pitch with an agent name or report a task to get started.";
      const snapshot = JSON.stringify(rows);
      if (snapshot === previous) return;
      previous = snapshot;
      list.replaceChildren();
      for (const [status, label] of [["waiting", "Waiting"], ["running", "Running"], ["answered", "Answered"], ["finished", "Finished"]]) {
        const group = rows.filter(r => r.status === status);
        if (!group.length) continue;
        list.append(el("h2", status, label + " · " + group.length));
        for (const r of group) {
          const entry = el("article", "entry"), who = el("div"), task = el("div", "task", r.task);
          const time = el("time", null, new Date(r.updated_at).toLocaleString());
          time.dateTime = r.updated_at;
          const stamp = el("small");
          stamp.append(time);
          who.append(el("strong", null, r.agent), stamp);
          task.append(el("small", null, [r.project, r.branch].filter(Boolean).join(" · ")));
          entry.append(who, task);
          if (r.pitch_id) {
            const link = el("a", null, status === "waiting" ? "Review pitch" : "View decision");
            link.href = "#/pitch/" + encodeURIComponent(r.pitch_id);
            entry.append(link);
          }
          list.append(entry);
        }
      }
    } catch (err) {
      notice.hidden = false;
      notice.textContent = "Could not refresh activity. Retrying…";
    } finally {
      pending = false;
    }
  });
};
