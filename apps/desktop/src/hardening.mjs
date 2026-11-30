// Everything that keeps the window from being used to inspect, tamper with or attack the app.
//
// The app is a local study tool, so nothing secret lives in the page. Still, a student should not be able to open the developer tools
// by accident, and a hostile page or link must never be able to do more than show text: no developer tools, no extra windows, no
// embedded pages, no navigation away from the app, and no powers beyond the few the app grants itself.

/** True for the keys that open developer tools or the page source in a browser or Electron. */
export function isDevToolsShortcut(input) {
  if (!input || input.type !== 'keyDown') return false;
  const key = String(input.key || '').toLowerCase();
  if (key === 'f12') return true;
  const control = input.control || input.meta;
  if (control && input.shift && ['i', 'j', 'c'].includes(key)) return true;   // Ctrl/Cmd + Shift + I, J, C
  if (control && input.alt && ['i', 'j', 'c'].includes(key)) return true;     // Cmd + Option + I, J, C
  if (control && key === 'u') return true;                                     // view source
  return false;
}

/** Headers added to every page the app loads from its own server. */
export const SECURITY_HEADERS = {
  'Content-Security-Policy': ["frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'"],
  'X-Content-Type-Options': ['nosniff'],
  'Referrer-Policy': ['no-referrer'],
  'X-Frame-Options': ['DENY'],
};

/** Lock down every web page the app creates, now and later. `isLocal(url)` says whether an address is the app's own server. */
export function hardenWebContents(contents, { isLocal, packaged }) {
  if (packaged) {
    contents.on('before-input-event', (event, input) => {
      if (isDevToolsShortcut(input)) event.preventDefault();
    });
    contents.on('devtools-opened', () => contents.closeDevTools());
    contents.on('context-menu', event => event.preventDefault());   // no "Inspect" in the right-click menu
  }
  contents.on('will-attach-webview', event => event.preventDefault());
  contents.on('will-navigate', (event, url) => {
    if (!isLocal(url)) event.preventDefault();
  });
  contents.on('will-redirect', (event, url) => {
    if (!isLocal(url)) event.preventDefault();
  });
}

/** Add the security headers to responses from the app's own server only. */
export function addSecurityHeaders(session, isLocal) {
  session.webRequest.onHeadersReceived((details, callback) => {
    if (!isLocal(details.url)) return callback({ responseHeaders: details.responseHeaders });
    const headers = { ...details.responseHeaders };
    for (const [name, value] of Object.entries(SECURITY_HEADERS)) {
      for (const existing of Object.keys(headers)) if (existing.toLowerCase() === name.toLowerCase()) delete headers[existing];
      headers[name] = value;
    }
    callback({ responseHeaders: headers });
  });
}
