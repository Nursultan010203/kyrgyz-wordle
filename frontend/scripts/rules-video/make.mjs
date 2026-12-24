// Рендерит public/rules.mp4 и public/rules-poster.jpg в невидимом Chrome.
//   node scripts/rules-video/make.mjs [папка для контрольных кадров]
// Тексты и анимация — в scene.html, озвучка — voice/*.wav (см. narrate.py). Правила изменились → правим и запускаем снова.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import http from "node:http";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const pub = path.join(here, "../../public");
const stills = process.argv[2];
const browser = [
  process.env.CHROME_PATH,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
].find((p) => p && existsSync(p));
if (!browser) throw new Error("Chrome табылган жок: CHROME_PATH көрсөтүңүз");

const assets = {
  "/background.jpg": "image/jpeg",
  "/ornament.svg": "image/svg+xml",
  "/ornament-band.svg": "image/svg+xml",
};
const profile = mkdtempSync(path.join(tmpdir(), "rules-video-"));
let chrome;

const finish = (code) => {
  chrome?.once("exit", () => {
    try {
      rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
    } catch {
      /* временный профиль: система удалит сама */
    }
    process.exit(code);
  });
  chrome?.kill();
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");
  if (req.method === "POST") {
    const chunks = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      const body = Buffer.concat(chunks);
      const name = path.basename(url.pathname);
      res.end();
      if (name === "error") {
        console.error(body.toString());
        finish(1);
      } else if (name === "done") {
        finish(0);
      } else {
        const file = path.join(name.startsWith("still") ? stills : pub, name);
        writeFileSync(file, body);
        console.log(file, `${Math.round(body.length / 1024)} KB`);
      }
    });
  } else if (url.pathname === "/") {
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.end(readFileSync(path.join(here, "scene.html")));
  } else if (/^\/voice\/[a-z]+\.wav$/.test(url.pathname) && existsSync(path.join(here, url.pathname))) {
    res.setHeader("Content-Type", "audio/wav");
    res.end(readFileSync(path.join(here, url.pathname)));
  } else if (assets[url.pathname]) {
    res.setHeader("Content-Type", assets[url.pathname]);
    res.end(readFileSync(path.join(pub, url.pathname)));
  } else {
    res.writeHead(404).end();
  }
});

server.listen(0, "127.0.0.1", () => {
  const url = `http://127.0.0.1:${server.address().port}/${stills ? "?stills" : ""}`;
  chrome = spawn(browser, ["--headless=new", "--no-first-run", `--user-data-dir=${profile}`, url], {
    stdio: "ignore",
  });
});
setTimeout(() => {
  console.error("Убакыт бүттү");
  finish(1);
}, 100_000).unref();
