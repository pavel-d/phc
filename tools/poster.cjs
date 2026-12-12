// Bake the simulator's launcher for offline GLB viewers.
const { createCanvas, GlobalFonts } = require("@napi-rs/canvas");
const { JSDOM } = require("jsdom");
const { readFileSync } = require("node:fs");
const dom = new JSDOM(readFileSync("site/index.html", "utf8"), {
  runScripts: "outside-only",
  pretendToBeVisual: true,
});
const w = dom.window;
const screen = createCanvas(600, 450);
GlobalFonts.registerFromPath("site/plex.woff2", "Plex");
GlobalFonts.registerFromPath("site/manrope.woff2", "Manrope");
w.HTMLCanvasElement.prototype.getContext = () => screen.getContext("2d");
w.document.fonts = { ready: Promise.resolve() };
w.eval(readFileSync("site/sim.js", "utf8"));
process.stdout.write(screen.toBuffer("image/png"));
w.document.fonts.ready.then(() => w.close());
