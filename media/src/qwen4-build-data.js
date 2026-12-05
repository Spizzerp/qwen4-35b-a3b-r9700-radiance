// Numbers for qwen4-build.html (one build's capabilities, no comparison). One machine: Radeon AI PRO R9700, 32 GB,
// 5 Dec 2026: radiance 2.5.0 plus the six patches of this repository, davetha's IQ4R-V4 file with the DFlash2 drafter.
// BetterBench 0.6.1, 20 passes, thinking as served (results/betterbench/patched-thinking-default); the coding
// session is the chess build qwen4-250-wide-think-1; memory from the server's start-up report.
window.CARD = {
  loop: 8,                                            // seconds; the picture at t = 0 and t = loop is the same
  headline: ["290 tokens/s on BetterBench.", "550 tokens/s across four requests.", "One Radeon card, all local."],
  title: { over: "Qwen4-35B-A3B", under: "35B MoE model, 3B active · radiance 2.5.0 with the DFlash2 drafter",
           hw: "Radeon AI PRO R9700 · 32 GB · one card · <b>fully local</b>" },
  prefill: { title: "Reading a new prompt", sub: "tokens per second · nothing cached", hero: "9,626", unit: "tok/s", at: "47K prompt", max: 12000,
             rows: [["1.5K", 10073], ["5.9K", 9938], ["12K", 9780], ["24K", 9695], ["47K", 9626]] },
  ttft: { title: "Time to first token", sub: "short prompt · median of all categories", hero: "35", unit: "ms", at: "to the first token",
          label: "cold read of a whole new prompt, seconds", max: 5.4,
          cols: [["1.5K", 0.15], ["5.9K", 0.60], ["12K", 1.21], ["24K", 2.43], ["47K", 4.89]] },
  card: { title: "On the card", sub: "memory in use, of 31.9 GiB", hero: "9", unit: "s", at: "to load the model", total: 31.86,
          parts: [["weights", 18.5, "#d95926", ""], ["cache", 8.7, "#3987e5", "800K tokens"], ["working space and spare", 4.7, "#55544e", ""]],
          note: "plus 19.1 GiB in system memory:<br>the model's n-gram table, read by the card" },
  decode: { title: "Writing: tokens per second", sub: "BetterBench 0.6.1 · by category · median of 20 passes · thinking as served", max: 460,
            hero: "290", unit: "tok/s", at: "weighted across categories",
            cols: [["Math", "", 430], ["JSON", "", 382], ["File edit", "", 331], ["Code", "", 312], ["Summary", "", 290], ["Reasoning", "", 231], ["Chat", "", 231], ["Prose", "", 205]] },
  kinds: { title: "Requests at once", sub: "BetterBench · tokens per second in total", hero: "550", unit: "tok/s", at: "with 4 at once", max: 600,
           rows: [["1 request", 276], ["2 requests", 409], ["4 requests", 550]] },
  session: { title: "A real coding session", sub: "chess build through a coding agent · five stages", hero: "159", of: "of 159", at: "hidden tests",
             stats: [["174", "tok/s", "across the session"], ["41.0", "min", "start to finish"]] },
  table: { title: "The build", rows: [["Engine", "radiance 2.5.0 plus six patches of ours"],
           ["Weights", "4-bit experts · IQ4R-V4 file by davetha"], ["Drafting", "DFlash2 by RadixArk · copied text up to 16 tokens a step"],
           ["Context", "200K tokens a conversation · 800K cached in all"], ["At once", "4 conversations"], ["Thinking", "on, as the model ships"], ["Input", "text and images · tool calls"]] },
  foot: { lines: ["codeberg.org/StillDeadcode/radiance", "github.com/GGZ14/BetterBench"], note: "Unofficial · one machine · 5 Dec 2026" },
};
