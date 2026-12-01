"""Encryption for the private partner page.

The repo is public, so the partner deck is never committed in plain text:
  src/partners.html       plain-text source (gitignored, lives only on your machine)
  src/partners.html.enc   the same source, encrypted (committed)
  public/partners.html    a password page that decrypts the deck in the browser (committed)

Everything is AES-256-GCM with a key derived from the password by PBKDF2-SHA256,
which the browser's Web Crypto can undo. Set PARTNER_PASSWORD before building.
"""
import base64, json, os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERATIONS = 600_000
b64 = lambda b: base64.b64encode(b).decode()


def _key(password, salt, iterations=ITERATIONS):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations).derive(password.encode())


def seal(text, password):
    salt, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(password, salt)).encrypt(iv, text.encode(), None)
    return {'v': 1, 'iter': ITERATIONS, 'salt': b64(salt), 'iv': b64(iv), 'ct': b64(ct)}


def unseal(blob, password):
    d = lambda k: base64.b64decode(blob[k])
    return AESGCM(_key(password, d('salt'), blob['iter'])).decrypt(d('iv'), d('ct'), None).decode()


def seal_bytes(data, password):
    """Encrypt a binary file with the same scheme. Returns (header, ciphertext)."""
    salt, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(password, salt)).encrypt(iv, data, None)
    return {'v': 1, 'iter': ITERATIONS, 'salt': b64(salt), 'iv': b64(iv)}, ct


# Wording for each private page's password screen. The partner page keeps the original text.
GATES = {
    'partners': {
        'title': 'Partners · UNBROKEN with Dr. G',
        'eyebrow': 'Partners · Private',
        'intro': 'The Season One partner deck. Enter the password you were given.',
        'button': 'Open the deck',
        'key': 'bwdg-partner-pw',
        'contact': True,
    },
    'brandkit': {
        'title': 'Brand kit · UNBROKEN with Dr. G',
        'eyebrow': 'Brand kit · Private',
        'intro': 'Logos, fonts and production rules for the crew and partners. Enter the password you were given.',
        'button': 'Open the kit',
        'key': 'bwdg-brandkit-pw',
    },
}


def gate_page(blob, page='partners'):
    """A self-contained page: password form, then decrypt and swap in the private page."""
    g = GATES[page]
    html = GATE
    for k, v in (('<title>Partners · UNBROKEN with Dr. G</title>', '<title>%s</title>' % g['title']),
                 ('<p class="label">Partners · Private</p>', '<p class="label">%s</p>' % g['eyebrow']),
                 ('<p>The Season One partner deck. Enter the password you were given.</p>', '<p>%s</p>' % g['intro']),
                 ('>Open the deck</button>', '>%s</button>' % g['button']),
                 ("KEY = 'bwdg-partner-pw'", "KEY = '%s'" % g['key'])):
        assert k in html, k
        html = html.replace(k, v)
    if g.get('contact'):
        old = '<p class="label">No password? <a href="https://ig.me/m/unbrokenwithdrg">DM @unbrokenwithdrg</a></p>'
        assert old in html
        html = html.replace(old, CONTACT)
    return html.replace('/*BLOB*/null', json.dumps(blob, separators=(',', ':')))


def blob_from(page_html):
    """The encrypted payload of an already-built gate page, so its wording can be rebuilt without the password."""
    import re
    m = re.search(r'var BLOB = (\{"v":1,.*?\}), KEY', page_html)
    return json.loads(m.group(1)) if m else None

CONTACT = r'''<section class="contact" aria-labelledby="ct-h">
<p class="label" id="ct-h">No password yet?</p>
<p>Tell us about your brand and we'll get back to you with the deck.</p>
<form id="cf" novalidate>
<label class="label" for="cf-name">Name</label>
<input id="cf-name" name="name" autocomplete="name" maxlength="120" required>
<label class="label" for="cf-company">Company or brand</label>
<input id="cf-company" name="company" autocomplete="organization" maxlength="160">
<label class="label" for="cf-email">Email</label>
<input id="cf-email" name="email" type="email" autocomplete="email" autocapitalize="none" spellcheck="false" maxlength="200" required>
<label class="label" for="cf-msg">Message</label>
<textarea id="cf-msg" name="message" rows="4" maxlength="4000" required placeholder="What you have in mind: category, timing, budget, anything."></textarea>
<div class="hp" aria-hidden="true"><label for="cf-web">Website</label><input id="cf-web" name="website" tabindex="-1" autocomplete="off"></div>
<p class="msg" id="cf-status" role="status"></p>
<button type="submit" id="cf-go">Send</button>
</form>
<p class="label">Or <a href="https://ig.me/m/unbrokenwithdrg">DM @unbrokenwithdrg</a></p>
</section>
<script>
(function () {
  var f = document.getElementById('cf'); if (!f) return;
  var t = Date.now(), go = document.getElementById('cf-go'), st = document.getElementById('cf-status');
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var v = function (n) { return (f.elements[n].value || '').trim(); };
    if (!v('name') || !v('message') || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v('email'))) {
      st.textContent = 'Please add your name, a valid email and a message.';
      (!v('name') ? f.elements.name : !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v('email')) ? f.elements.email : f.elements.message).focus();
      return;
    }
    go.disabled = true; st.textContent = 'Sending…';
    fetch('/api/contact', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: v('name'), company: v('company'), email: v('email'), message: v('message'), website: v('website'), t: t }) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) { if (!r.ok || !d.ok) throw new Error(); }); })
      .then(function () { f.reset(); f.hidden = true; st.textContent = ''; var done = document.createElement('p'); done.className = 'msg'; done.setAttribute('role', 'status'); done.textContent = "Thanks. We'll be in touch soon."; f.parentNode.insertBefore(done, f); })
      .catch(function () { go.disabled = false; st.textContent = "That didn't send. Try again, or DM us on Instagram."; });
  });
})();
</script>'''


GATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Partners · UNBROKEN with Dr. G</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="theme-color" content="#0B0B0B">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:ital,wdth,wght@0,62..125,100..900;1,62..125,100..900&display=swap">
<style>
:root{--ink:#0B0B0B;--bone:#F1ECE3;--mute:#9B968C;color-scheme:dark}
*{box-sizing:border-box}html,body{margin:0;background:var(--ink);color:var(--bone)}
body{font-family:Archivo,"Helvetica Neue",Arial,sans-serif;min-height:100vh;min-height:100dvh;display:grid;place-items:center;padding:24px 16px;-webkit-font-smoothing:antialiased}
main{width:min(100%,460px);display:grid;gap:22px}
.label{font-weight:600;font-size:.82rem;letter-spacing:.26em;text-transform:uppercase;color:var(--mute);margin:0}
h1{font-style:italic;font-weight:900;font-stretch:62%;text-transform:uppercase;line-height:.9;font-size:clamp(2.6rem,9vw,4rem);margin:0}
p{margin:0;line-height:1.55}
form{display:grid;gap:12px;margin-top:6px}
input{font:inherit;font-size:1.05rem;color:var(--bone);background:transparent;border:0;border-bottom:2px solid var(--bone);padding:12px 2px;border-radius:0}
input:focus{outline:none;box-shadow:0 2px 0 var(--bone)}
textarea{font:inherit;font-size:1.05rem;line-height:1.45;color:var(--bone);background:transparent;border:2px solid var(--bone);padding:10px 12px;border-radius:0;resize:vertical;min-height:7.5em}
textarea::placeholder{color:var(--mute)}
textarea:focus{outline:none;box-shadow:0 0 0 1px var(--bone)}
.contact{display:grid;gap:14px;border-top:1px solid #2B2925;padding-top:26px;margin-top:6px}
.contact form{gap:10px}
.contact form .label{margin-top:8px}
.hp{position:absolute;left:-10000px;width:1px;height:1px;overflow:hidden}
[hidden]{display:none!important}
button{justify-self:start;font-family:inherit;font-style:italic;font-weight:900;font-stretch:75%;text-transform:uppercase;letter-spacing:.02em;font-size:1.05rem;line-height:1;padding:.75em 1.5em;background:var(--bone);color:var(--ink);border:0;cursor:pointer;clip-path:polygon(4% 0,100% 0,96% 100%,0 100%)}
button[disabled]{opacity:.6;cursor:progress}
:focus-visible{outline:2px solid var(--bone);outline-offset:3px}
.msg{color:var(--bone);font-weight:600;min-height:1.55em}
a{color:var(--bone)}
</style></head>
<body><main>
<p class="label">Partners · Private</p>
<h1>Different sports.<br>Same scars.</h1>
<p>The Season One partner deck. Enter the password you were given.</p>
<form id="f">
<label class="label" for="pw">Password</label>
<input id="pw" name="password" type="password" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" required autofocus>
<p class="msg" id="msg" role="alert"></p>
<button type="submit" id="go">Open the deck</button>
</form>
<noscript><p class="msg">This page needs JavaScript to unlock.</p></noscript>
<p class="label">No password? <a href="https://ig.me/m/unbrokenwithdrg">DM @unbrokenwithdrg</a></p>
</main>
<script>
(function () {
  var BLOB = /*BLOB*/null, KEY = 'bwdg-partner-pw';
  var bytes = function (s) { return Uint8Array.from(atob(s), function (c) { return c.charCodeAt(0); }); };
  function unlock(pw) {
    var enc = new TextEncoder();
    return crypto.subtle.importKey('raw', enc.encode(pw), 'PBKDF2', false, ['deriveKey'])
      .then(function (base) {
        return crypto.subtle.deriveKey({ name: 'PBKDF2', salt: bytes(BLOB.salt), iterations: BLOB.iter, hash: 'SHA-256' },
          base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
      })
      .then(function (key) { return crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes(BLOB.iv) }, key, bytes(BLOB.ct)); })
      .then(function (buf) { return new TextDecoder().decode(buf); });
  }
  function show(html, pw) {
    try { localStorage.setItem(KEY, pw); } catch (e) {}
    window.__bkpw = pw;
    document.open(); document.write(html); document.close();
  }
  var f = document.getElementById('f'), input = document.getElementById('pw'),
      msg = document.getElementById('msg'), go = document.getElementById('go');
  f.addEventListener('submit', function (e) {
    e.preventDefault();
    var pw = input.value.trim().toLowerCase(); go.disabled = true; msg.textContent = 'Opening…';
    unlock(pw).then(function (html) { show(html, pw); })
      .catch(function () { go.disabled = false; msg.textContent = 'That’s not it. Try again.'; input.select(); });
  });
  var saved = null;
  // /partners?lock (or any private page with ?lock) forgets the saved password on this device
  if (/[?&]lock\b/.test(location.search)) {
    try { localStorage.removeItem(KEY); } catch (e) {}
    try { history.replaceState(null, '', location.pathname); } catch (e) {}
  }
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  if (saved) {
    msg.textContent = 'Opening…';
    unlock(saved).then(function (html) { show(html, saved); })
      .catch(function () { msg.textContent = ''; try { localStorage.removeItem(KEY); } catch (e) {} });
  }
})();
</script>
</body></html>
'''
