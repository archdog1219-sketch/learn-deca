import assert from 'node:assert/strict';
import { test } from 'node:test';
import { SECURITY_HEADERS, addSecurityHeaders, hardenWebContents, isDevToolsShortcut } from '../src/hardening.mjs';

const key = (key, extra = {}) => ({ type: 'keyDown', key, control: false, meta: false, shift: false, alt: false, ...extra });

test('every way of opening developer tools or the page source is recognised', () => {
  assert.ok(isDevToolsShortcut(key('F12')));
  assert.ok(isDevToolsShortcut(key('I', { control: true, shift: true })));
  assert.ok(isDevToolsShortcut(key('j', { meta: true, shift: true })));
  assert.ok(isDevToolsShortcut(key('c', { meta: true, alt: true })));
  assert.ok(isDevToolsShortcut(key('i', { meta: true, alt: true })));
  assert.ok(isDevToolsShortcut(key('u', { control: true })));
});

test('ordinary typing and the usual shortcuts are left alone', () => {
  for (const input of [key('i'), key('a', { control: true }), key('r', { meta: true }), key('Tab'), key('c', { meta: true }), key('v', { control: true }), { type: 'keyUp', key: 'F12' }]) {
    assert.equal(isDevToolsShortcut(input), false, JSON.stringify(input));
  }
});

function fakeContents() {
  const handlers = {};
  return {
    handlers, closed: 0,
    on(name, fn) { handlers[name] = fn; },
    closeDevTools() { this.closed += 1; },
  };
}
const local = url => url.startsWith('http://127.0.0.1:18802/');
const event = () => ({ prevented: false, preventDefault() { this.prevented = true; } });

test('a packaged app blocks the shortcuts, closes developer tools if they open, and has no Inspect menu', () => {
  const c = fakeContents();
  hardenWebContents(c, { isLocal: local, packaged: true });
  const e = event();
  c.handlers['before-input-event'](e, key('F12'));
  assert.ok(e.prevented);
  const fine = event();
  c.handlers['before-input-event'](fine, key('a'));
  assert.equal(fine.prevented, false);
  c.handlers['devtools-opened']();
  assert.equal(c.closed, 1);
  const menu = event();
  c.handlers['context-menu'](menu);
  assert.ok(menu.prevented);
});

test('a development run keeps the developer tools, but pages still cannot embed webviews or leave the app', () => {
  const c = fakeContents();
  hardenWebContents(c, { isLocal: local, packaged: false });
  assert.equal(c.handlers['before-input-event'], undefined);
  const wv = event();
  c.handlers['will-attach-webview'](wv);
  assert.ok(wv.prevented);
  const away = event();
  c.handlers['will-navigate'](away, 'https://evil.example/');
  assert.ok(away.prevented);
  const home = event();
  c.handlers['will-navigate'](home, 'http://127.0.0.1:18802/sat/home');
  assert.equal(home.prevented, false);
  const redirect = event();
  c.handlers['will-redirect'](redirect, 'file:///etc/passwd');
  assert.ok(redirect.prevented);
});

test('the security headers go on the app\'s own pages only and replace any weaker ones', () => {
  let listener;
  addSecurityHeaders({ webRequest: { onHeadersReceived: fn => { listener = fn; } } }, local);
  let out;
  listener({ url: 'http://127.0.0.1:18802/sat/home', responseHeaders: { 'content-security-policy': ['default-src *'] } }, r => { out = r.responseHeaders; });
  assert.deepEqual(out['Content-Security-Policy'], SECURITY_HEADERS['Content-Security-Policy']);
  assert.equal(out['content-security-policy'], undefined);
  assert.ok(out['X-Frame-Options'] && out['X-Content-Type-Options']);
  listener({ url: 'https://example.com/', responseHeaders: { a: ['b'] } }, r => { out = r.responseHeaders; });
  assert.deepEqual(out, { a: ['b'] });
  assert.match(SECURITY_HEADERS['Content-Security-Policy'][0], /object-src 'none'/);
});
