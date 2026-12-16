// Partner inquiry form on the /partners password screen.
// The browser posts JSON here; this checks it, drops obvious bots, and relays it by email
// through FormSubmit (formsubmit.co) to the inbox below. A CONTACT_EMAIL environment variable in
// Vercel, if set, takes precedence (use it to keep the address out of this public repo).
// FormSubmit needs a one-time activation: the first message sends an "Activate Form" email to
// that inbox, and nothing is delivered until that link is clicked.

const LIMITS = { name: 120, company: 160, email: 200, message: 4000 };
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const SITE = 'https://www.unbrokenwithdrg.com';
const INBOX = 'reed@unbrokenwithdrg.com';

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return res.status(405).json({ ok: false, error: 'method' });
  }
  const to = process.env.CONTACT_EMAIL || INBOX;

  let body = req.body;
  if (typeof body === 'string') { try { body = JSON.parse(body); } catch (e) { body = {}; } }
  body = body || {};

  // Bots: a hidden field people never see, and forms sent within 3 seconds of the page loading.
  // Answer "ok" so they don't learn anything.
  if (body.website) return res.status(200).json({ ok: true });
  if (typeof body.t === 'number' && Date.now() - body.t < 3000) return res.status(200).json({ ok: true });

  const field = (k) => String(body[k] == null ? '' : body[k]).replace(/\s+$/g, '').trim().slice(0, LIMITS[k]);
  const name = field('name'), company = field('company'), email = field('email'), message = field('message');
  if (!name || !message || !EMAIL.test(email)) return res.status(400).json({ ok: false, error: 'invalid' });

  try {
    const r = await fetch('https://formsubmit.co/ajax/' + encodeURIComponent(to), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json', Origin: SITE, Referer: SITE + '/partners' },
      body: JSON.stringify({
        _subject: 'UNBROKEN partner inquiry: ' + (company || name),
        _template: 'table',
        _captcha: 'false',
        _replyto: email,
        Name: name,
        Company: company || '(not given)',
        Email: email,
        Message: message,
        Sent_from: SITE + '/partners',
      }),
    });
    let data = {};
    try { data = await r.json(); } catch (e) {}
    if (r.ok && String(data.success) === 'true') return res.status(200).json({ ok: true });
    console.error('contact relay refused', r.status, data && data.message);
  } catch (e) {
    console.error('contact relay failed', e && e.message);
  }
  return res.status(502).json({ ok: false, error: 'relay' });
};
