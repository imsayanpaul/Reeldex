// The server snapshot stays intact. Removing a failed edit rolls back just that
// click, and removing a confirmed edit leaves any newer clicks visible.
export function previewSteps(reels, changes, token) {
  if (!reels || !changes.some(c => !c.body.tool_key)) return reels;
  const visible = { ...reels };
  for (const change of changes) {
    const { id, body } = change;
    if (change.token !== token || body.tool_key || !visible[id]) continue;
    if (body.favourite !== undefined) {
      visible[id] = { ...visible[id], favourite: body.favourite };
      continue;
    }
    const row = visible[id];
    visible[id] = {
      ...row,
      steps: row.steps.map(step => step.key === body.step_key ? { ...step, done: body.done ?? step.done, kept: body.kept ?? step.kept } : step),
    };
  }
  return visible;
}

// Reels can refresh before the library. Keep tab counts, source lists and the
// first source used for tool edits in sync until the new library arrives.
export function toolsForReels(tools, reels) {
  if (!tools) return tools;
  const ids = new Set(reels.map(reel => reel.id));
  return tools.flatMap(tool => {
    const sources = tool.sources.filter(id => ids.has(id));
    if (!sources.length) return [];
    return sources.length === tool.sources.length ? tool : { ...tool, sources };
  });
}

export function previewTools(tools, changes, token) {
  const updates = changes.filter(c => c.token === token && c.body.tool_key);
  if (!tools || !updates.length) return tools;
  return tools.map(tool => {
    let next = tool;
    for (const { body } of updates) {
      if (body.tool_key === tool.key) {
        next = { ...next, favourite: body.favourite ?? next.favourite, tried: body.tried ?? next.tried };
      }
    }
    return next;
  });
}
