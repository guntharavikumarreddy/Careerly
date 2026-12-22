window.addEventListener("beforeinstallprompt", event => {
  event.preventDefault();
  window.careerlyPrompt = event;
});
if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}
