/* settings.jsx — the real Settings screen (spec 2026-07-31 §5).
 *
 * Theme moves here out of TweaksPanel, which is prototyping scaffolding
 * (__activate_edit_mode host protocol) and unreachable for a real user.
 * Preferences persist to localStorage only — no schema change (spec D6).
 */
const { useState: useStateSet, useEffect: useEffectSet } = React;

const SET_CARD = {
  background: 'var(--bg-surface)', border: '1px solid var(--border)',
  borderRadius: 13, overflow: 'hidden', marginBottom: 4,
};
const SET_GROUP = {
  font: '700 10px Inter, sans-serif', letterSpacing: '.13em', textTransform: 'uppercase',
  color: 'var(--cyan)', margin: '18px 4px 7px',
};
const SET_ROW = {
  display: 'flex', alignItems: 'center', gap: 11, padding: '13px 14px',
  borderTop: '1px solid var(--border)',
};

function SetRow({ name, desc, children, danger, onClick, first, disabled }) {
  return (
    <div onClick={disabled ? undefined : onClick}
      style={{ ...SET_ROW, borderTop: first ? 'none' : SET_ROW.borderTop,
        cursor: onClick && !disabled ? 'pointer' : 'default',
        opacity: disabled ? 0.55 : 1 }}>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontWeight: 600, fontSize: 13,
          color: danger ? '#b91c1c' : 'var(--ink-1)' }}>{name}</div>
        {desc ? <div style={{ fontSize: 11.5, color: 'var(--ink-3)', marginTop: 2 }}>{desc}</div> : null}
      </div>
      {children}
    </div>
  );
}

function SetSegment({ value, options, onChange }) {
  return (
    <div style={{ display: 'flex', background: 'var(--bg-tinted)', borderRadius: 8,
      padding: 2, flexShrink: 0 }}>
      {options.map(o => (
        <button key={o.value} onClick={() => onChange(o.value)} style={{
          font: '700 11px Inter, sans-serif', padding: '5px 11px', borderRadius: 6,
          border: 'none', cursor: 'pointer',
          background: value === o.value ? 'var(--bg-surface)' : 'transparent',
          color: value === o.value ? 'var(--ink-1)' : 'var(--ink-3)',
        }}>{o.label}</button>
      ))}
    </div>
  );
}

/* Push toggle. Reads/toggles the push subscription via window.saPush (defined
   in index.html). This replaced the hamburger menu's NotifRow, which this
   branch deleted along with its last call site. */
function SetPushToggle() {
  const [state, setState] = useStateSet('loading');
  useEffectSet(() => {
    let alive = true;
    if (window.saPush) window.saPush.status().then(s => { if (alive) setState(s); });
    else setState('unsupported');
    return () => { alive = false; };
  }, []);
  const LABEL = { on: 'On', off: 'Off', pending: '…', loading: '…',
                  denied: 'Blocked', unsupported: 'N/A', unconfigured: 'Off' };
  const locked = ['unsupported', 'denied', 'loading', 'pending'].indexOf(state) !== -1;
  const on = state === 'on';
  const toggle = async () => {
    if (!window.saPush || locked) return;
    setState('pending');
    setState(on ? await window.saPush.disable() : await window.saPush.enable());
  };
  return (
    <button onClick={toggle} disabled={locked} style={{
      font: '700 11px Inter, sans-serif', padding: '6px 13px', borderRadius: 999,
      border: '1px solid var(--border)', cursor: locked ? 'default' : 'pointer',
      background: on ? 'var(--bg-tinted)' : 'transparent',
      color: on ? 'var(--cyan)' : 'var(--ink-3)', flexShrink: 0,
    }}>{LABEL[state] || state}</button>
  );
}

function SettingsPage({ onNav, theme, setTheme }) {
  const [user, setUser] = useStateSet(null);
  useEffectSet(() => {
    let alive = true;
    fetch('/auth/me').then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d) setUser(d.user); }).catch(() => {});
    return () => { alive = false; };
  }, []);
  const [sub, setSub] = useStateSet(null);        // null | 'invites' | 'delete' | 'password'
  if (sub === 'password') return <SetPassword onBack={() => setSub(null)}/>;
  if (sub === 'invites') return <SetInvites onBack={() => setSub(null)}/>;
  if (sub === 'delete')  return <SetDelete onBack={() => setSub(null)} onNav={onNav}/>;

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-base)', padding: '18px 16px 90px' }}>
      <div style={{ maxWidth: 640, margin: '0 auto' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 4 }}>
          <button onClick={() => onNav && onNav('home')} style={{ width: 36, height: 36,
            borderRadius: 10, border: '1px solid var(--border)', background: 'var(--bg-surface)',
            display: 'grid', placeItems: 'center', cursor: 'pointer' }}>
            <Icon.ChevronL size={16}/>
          </button>
          <div style={{ fontSize: 20, fontWeight: 800, color: 'var(--ink-1)' }}>Settings</div>
        </div>

        <div style={SET_GROUP}>Account</div>
        <div style={SET_CARD}>
          <SetRow first name={(user && user.display_name) || 'Signed in'}
            desc={user ? user.email + ' · ' + user.role : 'loading…'}/>
          {user ? (
            <SetRow name="Change password"
              desc="Needs your current password; signs your other devices out"
              onClick={() => setSub('password')}>
              <span style={{ color: 'var(--ink-3)' }}>›</span>
            </SetRow>
          ) : null}
          {user && user.role === 'owner' ? (
            <SetRow name="Invite a friend" desc="Create a code someone can sign up with"
              onClick={() => setSub('invites')}>
              <span style={{ color: 'var(--ink-3)' }}>›</span>
            </SetRow>
          ) : null}
        </div>

        <div style={SET_GROUP}>Notifications</div>
        <div style={SET_CARD}>
          <SetRow first name="Push on this device"
            desc="Morning brief, EOD digest, weekly review and alerts">
            <SetPushToggle/>
          </SetRow>
        </div>
        <div style={{ fontSize: 11.5, color: 'var(--ink-3)', margin: '7px 4px 0' }}>
          Push is all-or-nothing today. Per-kind control needs a server-side preference —
          it's on the backlog.
        </div>

        <div style={SET_GROUP}>Appearance</div>
        <div style={SET_CARD}>
          <SetRow first name="Theme" desc="Applies across the app">
            <SetSegment value={theme} onChange={setTheme} options={[
              { value: 'light', label: 'Light' },
              { value: 'dark', label: 'Dark' },
            ]}/>
          </SetRow>
        </div>

        <div style={SET_GROUP}>Data &amp; privacy</div>
        <div style={SET_CARD}>
          {/* The server 403s an owner self-delete by design (auth_api.py's
              delete_account), and the global fetch wrapper turns ANY 403 into
              window.prompt('This action needs the API key…') — so leaving this
              live meant the most destructive control in the app opened with an
              unrelated credential prompt, and you only saw the real reason
              after cancelling it. The owner is also the only real user today.

              Disabled-with-a-reason rather than hidden: "can I delete my
              data?" is a question that deserves an answer on screen, and a
              silently absent row answers it badly. Rendered disabled until the
              role is known, so the live row can't flash during /auth/me. */}
          {user && user.role !== 'owner' ? (
            <SetRow first danger name="Delete my account"
              desc="Erases your portfolio, chats and personal data. Cannot be undone."
              onClick={() => setSub('delete')}>
              <span style={{ color: 'var(--ink-3)' }}>›</span>
            </SetRow>
          ) : (
            <SetRow first disabled name="Delete my account"
              desc={user
                ? 'Owner accounts cannot be deleted — this is the account that runs the research pipeline.'
                : 'Checking your account…'}/>
          )}
        </div>

        <div style={SET_GROUP}>About</div>
        <div style={SET_CARD}>
          <SetRow first name="Version" ><span style={{ fontSize: 12,
            color: 'var(--ink-3)' }}>2.0.0</span></SetRow>
          <SetRow name="Research tool — never advice"
            desc="Information only. Not a SEBI-registered adviser."/>
        </div>
      </div>
    </div>
  );
}

function SetInvites({ onBack }) {
  const [invites, setInvites] = useStateSet(null);
  const [busy, setBusy] = useStateSet(false);
  const [err, setErr] = useStateSet('');

  const load = () => {
    fetch('/auth/invites').then(r => r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status)))
      .then(d => setInvites(d.invites || []))
      .catch(e => setErr(String(e.message || e)));
  };
  useEffectSet(load, []);

  const create = async () => {
    setBusy(true); setErr('');
    try {
      const r = await fetch('/auth/invites', { method: 'POST' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      load();
    } catch (e) { setErr(String(e.message || e)); }
    setBusy(false);
  };

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-base)', padding: '18px 16px 90px' }}>
      <div style={{ maxWidth: 640, margin: '0 auto' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
          <button onClick={onBack} style={{ width: 36, height: 36, borderRadius: 10,
            border: '1px solid var(--border)', background: 'var(--bg-surface)',
            display: 'grid', placeItems: 'center', cursor: 'pointer' }}>
            <Icon.ChevronL size={16}/>
          </button>
          <div style={{ fontSize: 20, fontWeight: 800, color: 'var(--ink-1)' }}>Invite a friend</div>
        </div>

        <div style={{ fontSize: 12.5, color: 'var(--ink-2)', marginBottom: 14, lineHeight: 1.5 }}>
          Signup needs an invite code. Create one and send it over — they enter it on the
          signup screen.
        </div>

        <button onClick={create} disabled={busy} style={{
          padding: '11px 18px', borderRadius: 999, border: 'none', cursor: 'pointer',
          background: 'var(--cyan)', color: '#fff', font: '700 13px Inter, sans-serif',
          opacity: busy ? .6 : 1, marginBottom: 16,
        }}>{busy ? 'Creating…' : 'Create invite code'}</button>

        {err ? <div style={{ color: '#b91c1c', fontSize: 12.5, marginBottom: 12 }}>{err}</div> : null}

        {invites === null ? <div style={{ color: 'var(--ink-3)' }}>Loading…</div>
         : invites.length === 0 ? <div style={{ color: 'var(--ink-3)', fontSize: 12.5 }}>
             No invites yet.</div>
         : (
          <div style={SET_CARD}>
            {invites.map((iv, i) => (
              <SetRow key={i} first={i === 0}
                name={<span style={{ fontFamily: '"JetBrains Mono", monospace' }}>
                  {iv.code || iv}</span>}
                desc={iv.used_by ? 'used' : 'unused'}>
                <button onClick={() => navigator.clipboard &&
                  navigator.clipboard.writeText(iv.code || iv)} style={{
                  font: '700 11px Inter, sans-serif', padding: '5px 11px', borderRadius: 999,
                  border: '1px solid var(--border)', background: 'transparent',
                  color: 'var(--cyan)', cursor: 'pointer' }}>Copy</button>
              </SetRow>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/* FIX-066: change the password with the old one. There is no reset by email,
   so the new one is typed twice: a typo would otherwise lock the account. A
   wrong old password comes back 400 with the server's reason (a 401 would
   sign this browser out, a 403 would open the API key prompt). */
function SetPassword({ onBack }) {
  const [oldPw, setOldPw] = useStateSet('');
  const [newPw, setNewPw] = useStateSet('');
  const [again, setAgain] = useStateSet('');
  const [busy, setBusy] = useStateSet(false);
  const [err, setErr] = useStateSet('');
  const [done, setDone] = useStateSet(false);

  const go = async (e) => {
    if (e) e.preventDefault();
    if (busy) return;
    setErr(''); setDone(false);
    if (newPw.length < 10) { setErr('The new password needs at least 10 characters.'); return; }
    if (newPw !== again) { setErr('The two new passwords are not the same.'); return; }
    setBusy(true);
    try {
      const r = await fetch('/auth/password', {
        method: 'POST', saNoKeyPrompt: true,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ old_password: oldPw, new_password: newPw }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) {
        throw new Error(typeof d.detail === 'string' ? d.detail
          : 'The password was not changed. Try again.');
      }
      setOldPw(''); setNewPw(''); setAgain(''); setDone(true);
    } catch (e2) { setErr(String(e2.message || e2)); }
    setBusy(false);
  };

  const field = (label, value, set, auto) => (
    <label style={{ display: 'block', marginBottom: 12 }}>
      <div style={{ fontSize: 12.5, color: 'var(--ink-2)', marginBottom: 6 }}>{label}</div>
      <input type="password" value={value} autoComplete={auto}
        onChange={e => { set(e.target.value); setDone(false); }}
        style={{ width: '100%', maxWidth: 360, padding: '10px 12px', borderRadius: 10,
          border: '1px solid var(--border)', background: 'var(--bg-surface)',
          color: 'var(--ink-1)', fontSize: 14, outline: 'none', boxSizing: 'border-box' }}/>
    </label>
  );

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-base)', padding: '18px 16px 90px' }}>
      <div style={{ maxWidth: 640, margin: '0 auto' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
          <button onClick={onBack} aria-label="Back" style={{ width: 36, height: 36, borderRadius: 10,
            border: '1px solid var(--border)', background: 'var(--bg-surface)',
            display: 'grid', placeItems: 'center', cursor: 'pointer' }}>
            <Icon.ChevronL size={16}/>
          </button>
          <div style={{ fontSize: 20, fontWeight: 800, color: 'var(--ink-1)' }}>Change password</div>
        </div>

        <div style={{ fontSize: 12.5, color: 'var(--ink-2)', marginBottom: 16, lineHeight: 1.5 }}>
          Your other devices are signed out when the password changes; this one stays
          signed in.
        </div>

        <form onSubmit={go}>
          {field('Current password', oldPw, setOldPw, 'current-password')}
          {field('New password (at least 10 characters)', newPw, setNewPw, 'new-password')}
          {field('New password again', again, setAgain, 'new-password')}

          {err ? <div role="alert" style={{ color: '#b91c1c', fontSize: 12.5, marginBottom: 12 }}>{err}</div> : null}
          {done ? <div role="status" style={{ color: 'var(--cyan)', fontSize: 12.5, marginBottom: 12 }}>
            Password changed. Your other devices are signed out.</div> : null}

          <button type="submit" disabled={busy} style={{
            padding: '11px 18px', borderRadius: 999, border: 'none',
            cursor: busy ? 'default' : 'pointer', background: 'var(--cyan)', color: '#fff',
            font: '700 13px Inter, sans-serif', opacity: busy ? .6 : 1,
          }}>{busy ? 'Changing…' : 'Change password'}</button>
        </form>
      </div>
    </div>
  );
}

function SetDelete({ onBack, onNav }) {
  const [typed, setTyped] = useStateSet('');
  const [busy, setBusy] = useStateSet(false);
  const [err, setErr] = useStateSet('');
  const armed = typed.trim().toUpperCase() === 'DELETE';

  const go = async () => {
    if (!armed) return;
    setBusy(true); setErr('');
    try {
      const r = await fetch('/auth/account', { method: 'DELETE' });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        throw new Error(d.detail || ('HTTP ' + r.status));
      }
      if (window.saClearToken) window.saClearToken();
      onNav && onNav('auth');
    } catch (e) { setErr(String(e.message || e)); setBusy(false); }
  };

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-base)', padding: '18px 16px 90px' }}>
      <div style={{ maxWidth: 640, margin: '0 auto' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
          <button onClick={onBack} style={{ width: 36, height: 36, borderRadius: 10,
            border: '1px solid var(--border)', background: 'var(--bg-surface)',
            display: 'grid', placeItems: 'center', cursor: 'pointer' }}>
            <Icon.ChevronL size={16}/>
          </button>
          <div style={{ fontSize: 20, fontWeight: 800, color: '#b91c1c' }}>Delete my account</div>
        </div>

        <div style={{ fontSize: 13, color: 'var(--ink-2)', lineHeight: 1.55, marginBottom: 18 }}>
          This erases your portfolio, holdings history, chat history and personal data
          across every store. It cannot be undone, and the data cannot be recovered.
        </div>

        <div style={{ fontSize: 12.5, color: 'var(--ink-2)', marginBottom: 8 }}>
          Type <b>DELETE</b> to confirm:
        </div>
        <input value={typed} onChange={e => setTyped(e.target.value)} placeholder="DELETE"
          style={{ width: '100%', maxWidth: 260, padding: '10px 12px', borderRadius: 10,
            border: '1px solid var(--border)', background: 'var(--bg-surface)',
            fontSize: 14, outline: 'none', marginBottom: 16, boxSizing: 'border-box' }}/>

        {err ? <div style={{ color: '#b91c1c', fontSize: 12.5, marginBottom: 12 }}>{err}</div> : null}

        <div>
          <button onClick={go} disabled={!armed || busy} style={{
            padding: '11px 18px', borderRadius: 999, border: 'none',
            cursor: armed && !busy ? 'pointer' : 'default',
            background: armed ? '#b91c1c' : 'var(--bg-tinted)',
            color: armed ? '#fff' : 'var(--ink-3)', font: '700 13px Inter, sans-serif',
          }}>{busy ? 'Deleting…' : 'Delete my account permanently'}</button>
        </div>
      </div>
    </div>
  );
}

window.SettingsPage = SettingsPage;
