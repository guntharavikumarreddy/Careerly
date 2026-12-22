// Never cache private pages, API requests, documents or interview audio.
self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || request.mode !== "navigate" ||
      url.origin !== self.location.origin || url.pathname !== "/") return;
  event.respondWith(fetch(request).catch(() => new Response(
    `<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Careerly offline</title>
    <style>body{font:18px/1.55 system-ui;color:#14283f;max-width:32rem;margin:10vh auto;padding:24px}a,h1{color:#00775f}button{background:#00775f;border:0;padding:14px;color:white;border-radius:12px;font:inherit}</style>
    <h1>Careerly</h1><p>You're offline. Reconnect to access your workspace.</p>
    <h2>Practice a question</h2><p id="question">Tell me about a project you are proud of. What did you personally contribute?</p>
    <p>Describe the situation, your actions and the result.</p>
    <button>Next question</button> &nbsp; <a href="/">Reconnect</a>
    <script>const questions=["How did you resolve a disagreement with a teammate?","Describe a mistake and what you changed afterward.","How do you prioritize competing deadlines?","What skill did you learn recently and how did you use it?",document.querySelector("#question").textContent];let index=0;document.querySelector("button").onclick=()=>document.querySelector("#question").textContent=questions[index++%questions.length];</script>`,
    {headers:{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store"}})));
});
