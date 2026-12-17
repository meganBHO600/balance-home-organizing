/**
 * The /admin editor screen.
 *
 * The screen itself is admin-editor.html, a plain HTML file that the bundler
 * imports as text. Keeping it as real HTML (rather than a string inside this
 * file) means its script needs no escaping and the file can be opened and
 * tested on its own.
 */
import page from './admin-editor.html';

const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export function adminPage(user) {
  return page.replace('@@USER@@', () => esc(user));
}
