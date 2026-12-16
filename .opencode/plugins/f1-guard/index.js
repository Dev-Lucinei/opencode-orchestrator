export default {
  id: "f1-guard",
  async setup(ctx) {
    const logPath = (ctx.location?.directory || process.cwd()) + "/workspace/f1-plugin.log";
    const fs = await import("node:fs");
    const log = (obj) => {
      try { fs.appendFileSync(logPath, JSON.stringify({ ts: new Date().toISOString(), ...obj }) + "\n"); } catch {}
    };
    log({ event: "plugin_loaded", id: "f1-guard", dir: ctx.location?.directory });

    await ctx.permission.hook("evaluate", async (event) => {
      const rec = { hook: "permission.evaluate", action: event.action, resources: event.resources, effect_before: event.effect };
      // deny específica: shell contendo marcador F1_DENY_THIS
      const resources = Array.isArray(event.resources) ? event.resources : [];
      const hit = event.action === "shell" && resources.some(r => typeof r === "string" && r.includes("F1_DENY_THIS"));
      if (hit) {
        event.effect = "deny";
        event.message = "F1_GUARD_DENY: shell command blocked by f1-guard PoC";
        rec.decision = "deny";
        rec.reason = "matched_f1_deny_marker";
      } else {
        rec.decision = "pass";
      }
      rec.effect_after = event.effect;
      log(rec);
    });

    await ctx.tool.hook("execute.before", async (event) => {
      log({ hook: "tool.execute.before", tool: event.tool, input_keys: event.input ? Object.keys(event.input) : [] , input_preview: JSON.stringify(event.input || {}).slice(0, 300) });
    });
  }
}
