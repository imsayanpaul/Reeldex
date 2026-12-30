// The server snapshot stays intact. Removing a failed edit rolls back just that
// click, and removing a confirmed edit leaves any newer clicks visible.
export function previewSteps(reels, changes, token) {
  if (!reels || !changes.length) return reels;
  const visible = { ...reels };
  for (const change of changes) {
    const { id, body } = change;
    if (change.token !== token || !visible[id]) continue;
    const row = visible[id];
    visible[id] = {
      ...row,
      steps: row.steps.map(step => step.key === body.step_key ? { ...step, done: body.done ?? step.done, kept: body.kept ?? step.kept } : step),
    };
  }
  return visible;
}
