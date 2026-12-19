"""FIX-067: the subscribe route stores only the browsers' push services, and the
chat reads the reversion prior from where the envelope keeps it."""
import asyncio
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import services.api.routes.delivery_api as dapi
import services.api.routes.ui_data as ui_data
from backend.shared.schemas.feedback import (
    ConvictionStreak, DailyForecast, PredictionEnvelope)

REPO = Path(__file__).resolve().parents[2]

# One endpoint in the shape each browser's push service issues.
REAL = [
    "https://fcm.googleapis.com/fcm/send/dXy:APA91b-abc_123",   # Chrome, Android
    "https://fcm.googleapis.com/wp/dXy:APA91b-abc",             # Chrome's newer path
    "https://android.googleapis.com/gcm/send/abc",              # old Chrome
    "https://jmt17.google.com/fcm/send/abc",                    # Chrome, some installs
    "https://updates.push.services.mozilla.com/wpush/v2/gAAAAA-b_c",  # Firefox
    "https://web.push.apple.com/QGuQyavXutnMH9",                # Safari, iOS
    "https://wns2-par02p.notify.windows.com/w/?token=BQYAAAD%2bx",    # Edge
    "https://FCM.googleapis.com:443/fcm/send/abc",
]

REFUSED = [
    "https://evil.example/x",
    "https://push.example/abc",
    "https://localhost/x",
    "https://127.0.0.1/x",
    "https://169.254.169.254/latest/meta-data/",
    "https://evilfcm.googleapis.com/x",
    "https://fcm.googleapis.com.evil.example/x",
    "https://evil.example/fcm.googleapis.com/x",
    "https://evil.example?https://fcm.googleapis.com/",
    "https://fcm.googleapis.com@evil.example/x",
    "https://evil.example\\@fcm.googleapis.com/x",     # urllib3 connects to evil.example
    "https://evil.example\\.notify.windows.com/x",
    "https://fcm.googleapis.com:8443/x",
    "https://.notify.windows.com/x",
    "https://notify.windows.com.evil.example/x",
    "https://fcm.googleapis.com/x y",
    "https://fcm.googleapis.com",                        # no path: not a subscription
    "http://fcm.googleapis.com/fcm/send/abc",
    " https://fcm.googleapis.com/fcm/send/abc",
]


def _client(monkeypatch, tmp_path):
    monkeypatch.setattr(dapi.settings, "DELIVERY_DATA_DIR", str(tmp_path), raising=False)
    app = FastAPI()
    app.include_router(dapi.router)
    return TestClient(app)


@pytest.mark.parametrize("endpoint", REFUSED)
def test_an_endpoint_outside_the_push_services_is_refused_and_not_stored(
        monkeypatch, tmp_path, endpoint):
    resp = _client(monkeypatch, tmp_path).post(
        "/delivery/push/subscribe", json={"endpoint": endpoint})
    assert resp.status_code == 422
    assert "push service" in resp.json()["detail"]
    assert not (tmp_path / "push_subscriptions.json").exists()


@pytest.mark.parametrize("endpoint", REAL)
def test_every_browser_push_service_is_accepted(monkeypatch, tmp_path, endpoint):
    resp = _client(monkeypatch, tmp_path).post(
        "/delivery/push/subscribe", json={"endpoint": endpoint})
    assert resp.status_code == 200, resp.text


def test_a_stored_subscription_is_kept_when_another_is_refused(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    assert c.post("/delivery/push/subscribe", json={"endpoint": REAL[0]}).status_code == 200
    assert c.post("/delivery/push/subscribe",
                  json={"endpoint": "https://evil.example/x"}).status_code == 422
    from core.delivery.channels import PushStore
    assert [s["endpoint"] for s in PushStore().list()] == [REAL[0]]


def test_the_chat_prediction_shows_the_stored_reversion_prior(monkeypatch, tmp_path):
    today = str(date.today())
    envelope = PredictionEnvelope(
        ticker="TCS", sector="it_sector", cycle_id=f"TCS_{today[:7]}",
        generated_at=f"{today}T09:00:00", base_close=100.0,
        daily_forecasts=[DailyForecast(
            day=1, date=today, predicted_close=101.0, predicted_verdict="BUY")],
        conviction_streak=ConvictionStreak(
            current_verdict="BUY", streak_days=10, reversion_prior=0.15),
    )
    folder = tmp_path / "it_sector" / "TCS"
    folder.mkdir(parents=True)
    (folder / f"TCS_{today[:7]}_prediction_envelope.json").write_text(
        envelope.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(ui_data, "_PREDICTIONS_DIR", tmp_path)

    text = asyncio.run(ui_data._chat_tool_rl_prediction("TCS"))

    assert "10 consecutive BUY days — reversion prior: 15%" in text


# The app's side of the refusal: enable() must not report alerts "on" when the
# server kept nothing. Runs index.html's own script block in node with stubs.
_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync(process.argv[2], 'utf8');
const src = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)]
  .map(m => m[1]).find(s => s.includes('window.saPush'));
(async () => {
  const out = [];
  for (const status of [200, 422, 429]) {
    let unsubscribed = false;
    const sub = { toJSON: () => ({ endpoint: 'https://x.example/1' }),
                  unsubscribe: async () => { unsubscribed = true; } };
    const ctx = {
      console: { warn() {} },
      navigator: { serviceWorker: { register: async () => {}, ready: Promise.resolve(
        { pushManager: { subscribe: async () => sub } }) } },
      Notification: { requestPermission: async () => 'granted' },
      atob: s => Buffer.from(s, 'base64').toString('binary'), Uint8Array,
      encodeURIComponent,
      fetch: async url => url.endsWith('public-key')
        ? { ok: true, json: async () => ({ public_key: 'AAAA' }) }
        : { ok: status === 200, status },
    };
    ctx.window = { addEventListener() {}, PushManager: 1, Notification: 1 };
    vm.createContext(ctx);
    vm.runInContext(src, ctx);
    const state = await ctx.window.saPush.enable();
    out.push(`${status}:${state}:${unsubscribed}`);
  }
  process.stdout.write(out.join(' '));
})().catch(e => { console.error(e); process.exit(1); });
"""


def test_the_app_does_not_say_on_when_the_server_refused(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH")
    harness = tmp_path / "push_enable.cjs"
    harness.write_text(_HARNESS, encoding="utf-8")
    proc = subprocess.run(
        [node, str(harness), str(REPO / "src" / "frontend" / "prototypes" / "index.html")],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    # 422 (not a push service): N/A. Any other refusal (429): off, can retry.
    assert proc.stdout == "200:on:false 422:unsupported:true 429:off:true"


@pytest.mark.parametrize("endpoint", REAL)
def test_the_stored_console_masks_every_accepted_endpoint(endpoint):
    """A push endpoint's path is the right to send to that browser."""
    from services.data.stores.console_archive import mask
    path = endpoint.split("/", 3)[3]
    assert path not in mask(f"push to {endpoint} failed")
