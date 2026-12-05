const MODULE_ID = "pf2e-homebrew-traits";

Hooks.on("createItem", async (item, _options, userId) => {
  if (userId !== game.user.id || !item.actor) return;
  const question = item.getFlag(MODULE_ID, "prompt");
  if (!question || item.getFlag(MODULE_ID, "detail")) return;

  const answer = await foundry.applications.api.DialogV2.prompt({
    window: { title: item.name },
    content: `<p>${question}</p><input name="detail" type="text" autofocus>`,
    ok: { label: "Save", callback: (event, button) => button.form.elements.detail.value.trim() },
    rejectClose: false,
  });
  if (!answer) return;

  await item.update({
    name: `${item.name} (${answer})`,
    [`flags.${MODULE_ID}.detail`]: answer,
  });
});